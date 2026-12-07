import hashlib
import os
import re
from contextlib import contextmanager
from decimal import Decimal
from urllib.parse import parse_qsl, urlsplit

import httpx
from azure.core.exceptions import AzureError, ResourceExistsError
from azure.storage.blob import BlobServiceClient, ContentSettings, PublicAccess
from pydantic import BaseModel, ValidationError

TEST_ORIGIN = "http://phoenixclub-check-frontend-1"
SOLR_URL = "http://solr:8983/solr/catalog"
BLOB_URL = "http://localhost:18121/labassets/catalog"
PAGE_SIZE = 100
MAX_PRODUCTS = 5000
MAX_IMAGE_BYTES = 5 * 1024 * 1024
IMAGE_PATH = re.compile(r"/static/uploads/([A-Za-z0-9_-]+)\.(jpg|jpeg|png|webp|gif)")
IMAGE_TYPES = {
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "png": "image/png",
    "webp": "image/webp",
    "gif": "image/gif",
}


class IntegrationError(RuntimeError):
    pass


class SourceImage(BaseModel):
    image_url: str


class Product(BaseModel):
    id: int
    name: str
    description: str | None
    specifications: str | None
    price: Decimal
    discount_price: Decimal | None
    stock: int
    category_id: int
    images: list[SourceImage]
    main_image_url: str | None


class ProductPage(BaseModel):
    items: list[Product]
    nextLink: str | None


class SearchHit(BaseModel):
    id: int
    name: str
    price: str
    stock: int
    category_id: int
    image_urls: list[str]
    source_api: str


class SearchResult(BaseModel):
    generation: str | None
    total: int
    items: list[SearchHit]


@contextmanager
def upstream(message: str, errors: tuple[type[Exception], ...]):
    try:
        yield
    except errors as error:
        raise IntegrationError(message) from error


def pages(source: httpx.Client):
    link = f"/api/products?skip=0&limit={PAGE_SIZE}"
    skip = 0
    found = set()
    expected = None
    while link:
        with upstream("Test shop returned an invalid catalog page or is unavailable", (
            httpx.HTTPError, ValueError, ValidationError, KeyError,
        )):
            response = source.get(link)
            response.raise_for_status()
            page = ProductPage.model_validate(response.json())
            total = int(response.headers["X-Total-Count"])
            if not 0 <= total <= MAX_PRODUCTS:
                raise ValueError("Catalog exceeds the lab's size limit")
            if expected is None:
                expected = total
            ids = {product.id for product in page.items}
            if total != expected or len(ids) != len(page.items) or ids & found:
                raise ValueError("Catalog changed during pagination")
            found.update(ids)
            link = page.nextLink
            if link:
                parsed = urlsplit(link)
                skip += PAGE_SIZE
                if (
                    (parsed.scheme, parsed.netloc, parsed.path, parsed.fragment) != ("", "", "/api/products", "")
                    or parse_qsl(parsed.query) != [("skip", str(skip)), ("limit", str(PAGE_SIZE))]
                    or len(page.items) != PAGE_SIZE
                    or skip >= expected
                ):
                    raise ValueError("Invalid catalog nextLink")
            elif len(found) != expected:
                raise ValueError("Incomplete catalog")
        yield page.items


def copy_image(source: httpx.Client, container, path: str) -> str:
    match = IMAGE_PATH.fullmatch(path)
    if not match:
        raise IntegrationError("Catalog image must use a local test shop upload path")
    extension = match[2]
    mime = IMAGE_TYPES[extension]
    with upstream("Unable to read a catalog image from the test shop", (httpx.HTTPError, ValueError)):
        with source.stream("GET", path) as response:
            response.raise_for_status()
            if response.headers.get("content-type", "").split(";")[0] != mime:
                raise ValueError("Unexpected image MIME type")
            image = bytearray()
            for chunk in response.iter_bytes(chunk_size=65536):
                image.extend(chunk)
                if len(image) > MAX_IMAGE_BYTES:
                    raise ValueError("Image exceeds the upload size limit")
    if not image:
        raise IntegrationError("A test shop catalog image is empty")
    key = f"{hashlib.sha256(image).hexdigest()}.{extension}"
    with upstream("Azurite could not store a catalog image", (AzureError,)):
        try:
            container.upload_blob(
                key,
                bytes(image),
                content_settings=ContentSettings(
                    content_type=mime, cache_control="public, max-age=31536000, immutable",
                ),
            )
        except ResourceExistsError:
            pass
    return f"{BLOB_URL}/{key}"


def solr_call(client: httpx.Client, method: str, route: str, **kwargs):
    with upstream("Solr did not complete the catalog operation", (httpx.HTTPError, ValueError, KeyError)):
        response = client.request(method, route, **kwargs)
        response.raise_for_status()
        payload = response.json()
        if payload["responseHeader"]["status"] != 0:
            raise ValueError("Solr reported a nonzero status")
    return payload


def product_document(job_id: str, product: Product, image_urls: list[str]) -> dict:
    price = product.price if product.discount_price is None else product.discount_price
    return {
        "id": f"{job_id}:{product.id}",
        "generation_s": job_id,
        "product_i": product.id,
        "name_s": product.name,
        "name_txt": product.name,
        "description_txt": product.description or "",
        "specifications_txt": product.specifications or "",
        "category_i": product.category_id,
        "stock_i": product.stock,
        "price_l": int(price * 100),
        "images_ss": image_urls,
    }


def sync_catalog(job_id: str) -> tuple[int, int]:
    if os.environ.get("CATALOG_ORIGIN") != TEST_ORIGIN:
        raise IntegrationError("The catalog origin must be the isolated Compose test shop")
    blob = BlobServiceClient.from_connection_string(
        os.environ["AZURE_STORAGE_CONNECTION_STRING"], api_version="2023-11-03",
        retry_total=0, connection_timeout=5, read_timeout=10,
    )
    with (
        blob,
        httpx.Client(base_url=TEST_ORIGIN, timeout=10, trust_env=False) as source,
        httpx.Client(base_url=SOLR_URL, timeout=30, trust_env=False) as index,
    ):
        container = blob.get_container_client("catalog")
        with upstream("Azurite is unavailable", (AzureError,)):
            try:
                container.create_container(public_access=PublicAccess.Blob)
            except ResourceExistsError:
                pass
        # A redelivery starts with a clean staging generation. Queries still use
        # the previous complete generation until the worker switches the pointer.
        solr_call(index, "POST", "update", json={"delete": {"query": f'generation_s:"{job_id}"'}})
        products = images = 0
        mirrored: dict[str, str] = {}
        for batch in pages(source):
            documents = []
            for product in batch:
                paths = [image.image_url for image in product.images]
                if product.main_image_url:
                    paths.insert(0, product.main_image_url)
                image_urls = []
                for path in dict.fromkeys(paths):
                    if path not in mirrored:
                        mirrored[path] = copy_image(source, container, path)
                    image_urls.append(mirrored[path])
                documents.append(product_document(job_id, product, image_urls))
                images += len(image_urls)
            if documents:
                solr_call(index, "POST", "update", json=documents)
            products += len(documents)
        solr_call(index, "POST", "update", json={"commit": {"waitSearcher": True}})
        return products, images


def purge_stale(keep: set[str]):
    query = " OR ".join(f'generation_s:"{job_id}"' for job_id in sorted(keep))
    with httpx.Client(base_url=SOLR_URL, timeout=30, trust_env=False) as index:
        solr_call(index, "POST", "update", params={"commit": "true"}, json={
            "delete": {"query": f"*:* AND NOT ({query})"},
        })


def search(generation: str | None, q: str, category_id: int | None, in_stock: bool, limit: int):
    terms = re.findall(r"[^\W_]+", q.lower())
    if generation is None or not terms:
        return SearchResult(generation=generation, total=0, items=[])
    filters = [f'generation_s:"{generation}"']
    if category_id is not None:
        filters.append(f"category_i:{category_id}")
    if in_stock:
        filters.append("stock_i:[1 TO *]")
    with httpx.Client(base_url=SOLR_URL, timeout=5, trust_env=False) as index:
        payload = solr_call(index, "GET", "select", params={
            "defType": "edismax",
            "q": " ".join(terms),
            "qf": "name_txt^4 description_txt specifications_txt",
            "mm": "100%",
            "fq": filters,
            "rows": limit,
            "sort": "score desc, product_i asc",
            "fl": "product_i,name_s,category_i,stock_i,price_l,images_ss",
        })["response"]
    items = [
        SearchHit(
            id=row["product_i"],
            name=row["name_s"],
            category_id=row["category_i"],
            stock=row["stock_i"],
            price=f'{Decimal(row["price_l"]) / 100:.2f}',
            image_urls=row.get("images_ss", []),
            source_api=f'http://localhost:18080/api/products/{row["product_i"]}',
        )
        for row in payload["docs"]
    ]
    return SearchResult(generation=generation, total=payload["numFound"], items=items)
