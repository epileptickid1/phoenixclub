import json
from html import escape
from typing import Annotated
from urllib.parse import urljoin, urlsplit
from xml.etree.ElementTree import Element, SubElement, tostring

from fastapi import APIRouter, Depends, Response
from fastapi.responses import HTMLResponse, PlainTextResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.catalog_products import PRODUCT_ID_LIMIT, load_product
from app.config import PUBLIC_URL
from app.database import get_db
from app.models import Product
from app.schemas import ProductResponse


router = APIRouter(include_in_schema=False)
Database = Annotated[AsyncSession, Depends(get_db)]
CONTACT_PATH = '/account?section=chat'
SITEMAP_SIZE = 49999
SITEMAP_NS = 'http://www.sitemaps.org/schemas/sitemap/0.9'


def product_url(id_: int) -> str:
    return f'{PUBLIC_URL}/product/{id_}'


def image_url(candidate: str | None, *, absolute: bool = True) -> str | None:
    if not candidate or not (source := candidate.strip()):
        return None
    try:
        target = urljoin(PUBLIC_URL + '/', source)
        parts = urlsplit(target)
        if parts.scheme in ('http', 'https') and parts.hostname and not parts.username and not parts.password:
            if not absolute and source.startswith('/') and not source.startswith('//'):
                return source
            return target
    except ValueError:
        pass
    return None


def json_script(value: dict) -> str:
    return json.dumps(value, ensure_ascii=False).replace('&', '\\u0026').replace('<', '\\u003c').replace('>', '\\u003e')


def product_metadata(product: ProductResponse) -> dict:
    name = ' '.join(product.name.split())
    description = ' '.join((product.description or '').split())
    condition = 'вживаний товар' if product.is_used else 'новий товар'
    description = description or f'{name} — {condition} у каталозі PhoenixClub.'
    if len(description) > 160:
        description = description[:159].rstrip() + '…'
    canonical = product_url(product.id)
    cover = image_url(product.main_image_url)
    price = product.discount_price if product.discount_price is not None else product.price
    offer = {
        '@type': 'Offer', 'url': canonical, 'price': format(price, '.2f'), 'priceCurrency': 'UAH',
        'availability': 'https://schema.org/' + ('InStock' if product.stock > 0 else 'OutOfStock'),
        'itemCondition': 'https://schema.org/' + ('UsedCondition' if product.is_used else 'NewCondition'),
    }
    structured = {'@context': 'https://schema.org', '@type': 'Product', 'name': name, 'description': description, 'offers': offer}
    if cover:
        structured['image'] = [cover]
    return {'title': f'{name} — PhoenixClub', 'name': name, 'description': description, 'url': canonical, 'image': cover, 'structured': structured}


def metadata_html(meta: dict) -> str:
    tags = [
        ('property', 'og:type', 'product'), ('property', 'og:site_name', 'PhoenixClub'),
        ('property', 'og:title', meta['title']), ('property', 'og:description', meta['description']),
        ('property', 'og:url', meta['url']), ('name', 'twitter:card', 'summary_large_image' if meta['image'] else 'summary'),
        ('name', 'twitter:title', meta['title']), ('name', 'twitter:description', meta['description']),
    ]
    if meta['image']:
        tags.extend([
            ('property', 'og:image', meta['image']), ('property', 'og:image:alt', meta['name']),
            ('name', 'twitter:image', meta['image']), ('name', 'twitter:image:alt', meta['name']),
        ])
    social = ''.join(f'<meta {attr}="{key}" content="{escape(value)}" data-product-head>' for attr, key, value in tags)
    return (
        f'<link rel="canonical" href="{escape(meta["url"])}" data-product-head>{social}'
        f'<script type="application/ld+json" data-product-head>{json_script(meta["structured"])}</script>'
    )


def page_shell(title: str, description: str, content: str, head: str = '', data: str = '') -> str:
    scripts = data + '<script type="module" src="/assets/shop.js"></script>' if data else ''
    return f'''<!doctype html>
<html lang="uk">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" content="{escape(description)}"><title>{escape(title)}</title>
<link rel="icon" type="image/svg+xml" href="/favicon.svg">
<link rel="stylesheet" href="/assets/shop.css">{head}</head>
<body><div id="app">{content}</div>{scripts}</body>
</html>'''


def product_html(product: ProductResponse) -> str:
    name = escape(product.name)
    source = image_url(product.main_image_url, absolute=False)
    photo = f'<img class="main-img" src="{escape(source)}" alt="{name}">' if source else '<p>Немає фото</p>'
    specs = (f'<section class="landing-details"><h2>Технічні характеристики</h2><p>{escape(product.specifications)}</p></section>'
             if product.specifications else '')
    price = product.discount_price if product.discount_price is not None else product.price
    former_price = f'<del>{product.price:.2f} ₴</del>' if product.discount_price is not None else ''
    stock = 'В наявності' if product.stock > 0 else 'Немає в наявності'
    condition = 'Вживаний товар' if product.is_used else 'Новий товар'
    description = escape(product.description or 'Опис відсутній для цього товару.')
    return f'''<main class="container-xl product-landing server-landing">
<nav class="landing-links" aria-label="Навігація"><a href="/">PhoenixClub</a><a href="/category/all">Каталог</a></nav>
<div class="row gy-4 gx-lg-5">
  <div class="col-lg-6"><div class="landing-photo">{photo}</div></div>
  <div class="col-lg-6">
    <p>{condition}</p><h1>{name}</h1><p>{stock}</p>
    <div class="landing-price">{former_price}<strong>{price:.2f} ₴</strong></div>
    <section class="landing-details"><h2>Опис товару</h2><p>{description}</p></section>{specs}
  </div>
</div>
<a class="landing-contact" href="{CONTACT_PATH}">Чат із магазином</a>
</main>'''


@router.api_route('/product/{id_}', methods=['GET', 'HEAD'])
@router.api_route('/product/{id_}/', methods=['GET', 'HEAD'])
async def product_page(id_: str, db: Database) -> HTMLResponse:
    product = None
    if 1 <= len(id_) <= 10 and id_.isascii() and id_.isdigit() and 0 < int(id_) <= PRODUCT_ID_LIMIT:
        product = await load_product(db, int(id_))
    if product is None:
        content = ('<main class="container-xl product-landing server-landing"><h1>Товар не знайдено</h1>'
                   '<p><a href="/category/all">Перейти до каталогу</a></p></main>')
        return HTMLResponse(page_shell('Товар не знайдено — PhoenixClub', 'Товар не знайдено.', content,
                                       '<meta name="robots" content="noindex" data-product-head>'),
                            status_code=404, headers={'Cache-Control': 'no-store'})
    meta = product_metadata(product)
    data = {'product': product.model_dump(mode='json'), 'metadata': meta}
    bootstrap = f'<script type="application/json" id="shop-product-data">{json_script(data)}</script>'
    return HTMLResponse(page_shell(meta['title'], meta['description'], product_html(product), metadata_html(meta), bootstrap),
                        headers={'Cache-Control': 'no-cache'})


@router.api_route('/robots.txt', methods=['GET', 'HEAD'], response_class=PlainTextResponse)
async def robots() -> str:
    return (f'User-agent: *\nDisallow: /admin\nDisallow: /account\nDisallow: /auth\n'
            f'Disallow: /checkout\nDisallow: /api/\nSitemap: {PUBLIC_URL}/sitemap.xml\n')


def sitemap_response(root: Element) -> Response:
    return Response(tostring(root, encoding='utf-8', xml_declaration=True), media_type='application/xml')


def sitemap_urlset(products: list[int], include_catalog: bool = False) -> Response:
    root = Element('urlset', {'xmlns': SITEMAP_NS})
    urls = [f'{PUBLIC_URL}/'] if include_catalog else []
    urls.extend(product_url(id_) for id_ in products)
    for url in urls:
        SubElement(SubElement(root, 'url'), 'loc').text = url
    return sitemap_response(root)


@router.api_route('/sitemap.xml', methods=['GET', 'HEAD'])
async def sitemap(db: Database) -> Response:
    products = list(await db.scalars(select(Product.id).order_by(Product.id).limit(SITEMAP_SIZE + 1)))
    if len(products) <= SITEMAP_SIZE:
        return sitemap_urlset(products, include_catalog=True)
    root = Element('sitemapindex', {'xmlns': SITEMAP_NS})
    SubElement(SubElement(root, 'sitemap'), 'loc').text = f'{PUBLIC_URL}/sitemap/0.xml'
    id_ = products[SITEMAP_SIZE - 1]
    while True:
        SubElement(SubElement(root, 'sitemap'), 'loc').text = f'{PUBLIC_URL}/sitemap/{id_}.xml'
        products = list(await db.scalars(select(Product.id).where(Product.id > id_).order_by(Product.id).limit(SITEMAP_SIZE + 1)))
        if len(products) <= SITEMAP_SIZE:
            return sitemap_response(root)
        id_ = products[SITEMAP_SIZE - 1]


@router.api_route('/sitemap/{after}.xml', methods=['GET', 'HEAD'])
async def sitemap_page(after: int, db: Database) -> Response:
    if not 0 <= after <= PRODUCT_ID_LIMIT:
        return Response(status_code=404)
    products = list(await db.scalars(select(Product.id).where(Product.id > after).order_by(Product.id).limit(SITEMAP_SIZE)))
    return sitemap_urlset(products, include_catalog=after == 0)
