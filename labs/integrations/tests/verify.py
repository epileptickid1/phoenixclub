"""Exercise the running integration lab with temporary fixtures in the test shop."""

import argparse
import io
import json
import time
from pathlib import Path
from uuid import uuid4

import httpx
from dotenv import dotenv_values
from PIL import Image

SHOP = "http://127.0.0.1:18080/api/"
LAB = "http://127.0.0.1:18102/api/"
LAMBDA = "http://127.0.0.1:18122/2015-03-31/functions/function/invocations"
ROOT = Path(__file__).resolve().parents[3]


def run_job(lab, expected="succeeded"):
    key = str(uuid4())
    headers = {"Idempotency-Key": key}
    for _ in range(2):
        accepted = lab.post("catalog/jobs", headers=headers)
        assert accepted.status_code == 202, accepted.text
        assert accepted.json()["id"] == key

    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        response = lab.get(f"catalog/jobs/{key}")
        response.raise_for_status()
        job = response.json()
        if job["status"] in ("succeeded", "failed"):
            assert job["status"] == expected, job
            print(f"Catalog job {key} {expected} after {job['attempts']} attempt(s)")
            return job
        time.sleep(0.25)
    raise AssertionError(f"Catalog job {key} timed out")


def search(lab, term, **params):
    response = lab.get("search", params={"q": term, **params})
    response.raise_for_status()
    return response.json()


def test_quote(lab, product_id):
    quote = lab.get("serverless/quote", params={"product_id": product_id, "quantity": 2})
    quote.raise_for_status()
    assert quote.json() == {
        "product_id": product_id, "quantity": 2, "unit_price": "99.95",
        "total": "199.90", "currency": "UAH",
    }
    too_many = lab.get("serverless/quote", params={"product_id": product_id, "quantity": 4})
    assert too_many.status_code == 409 and too_many.json()["available"] == 3, too_many.text
    bad_quantity = lab.get("serverless/quote", params={"product_id": product_id, "quantity": 0})
    assert bad_quantity.status_code == 422, bad_quantity.text
    event = {
        "version": "2.0", "routeKey": "GET /quote",
        "queryStringParameters": {"product_id": str(product_id), "quantity": "2"},
    }
    invocation = httpx.post(LAMBDA, json=event, timeout=15, trust_env=False)
    invocation.raise_for_status()
    assert invocation.json()["statusCode"] == 200
    assert json.loads(invocation.json()["body"]) == quote.json()
    print("Lambda returned the same quote through the lab API and the runtime invocation endpoint")


def test_catalog(lab):
    config = dotenv_values(ROOT / ".envs" / "test.env")
    if not config.get("TEST_ADMIN_PASSWORD") or config.get("WEB_PORT") != "18080":
        raise SystemExit("Generate .envs/test.env and start the isolated shop on port 18080 first.")
    with httpx.Client(base_url=SHOP, timeout=25, trust_env=False) as shop:
        shop.get("health").raise_for_status()
        login = shop.post("auth/login", json={
            "username": config["ADMIN_USERNAME"], "password": config["TEST_ADMIN_PASSWORD"],
        })
        login.raise_for_status()
        shop.headers["Authorization"] = "Bearer " + login.json()["access_token"]
        term = uuid4().hex
        replacement = uuid4().hex
        category = shop.post("categories", json={"name": f"Integration verification {term}"})
        category.raise_for_status()
        category_id = category.json()["id"]
        image = io.BytesIO()
        Image.new("RGB", (3, 3), "#62ab88").save(image, format="PNG")
        product_id = None
        try:
            created = shop.post("admin/products", data={
                "name": f"Repair kit {term}", "price": "125.00", "discount_price": "99.95",
                "category_id": category_id, "stock": 3, "description": "Bench maintenance",
            }, files={"images": ("sample.png", image.getvalue(), "image/png")})
            created.raise_for_status()
            product_id = created.json()["product_id"]

            job = run_job(lab)
            hits = search(lab, term, category_id=category_id, in_stock="true")
            assert hits["generation"] == job["id"]
            assert hits["total"] == 1 and hits["items"][0]["id"] == product_id, hits
            product = hits["items"][0]
            assert product["price"] == "99.95" and product["stock"] == 3, product
            assert search(lab, term, category_id=2147483647)["total"] == 0
            assert search(lab, "Bench maintenance", category_id=category_id)["total"] == 1
            photo = httpx.get(product["image_urls"][0], timeout=10, trust_env=False)
            photo.raise_for_status()
            assert photo.headers["content-type"] == "image/png"
            assert photo.content == image.getvalue()
            print("Lucene search returned the fixture and Azurite served the exact uploaded bytes")
            test_quote(lab, product_id)

            edited = shop.put(f"admin/products/{product_id}", json={"name": f"Repair kit {replacement}", "stock": 0})
            edited.raise_for_status()
            assert lab.get("serverless/quote", params={"product_id": product_id}).status_code == 409
            run_job(lab)
            fixed = search(lab, replacement)
            assert search(lab, term)["total"] == 0
            assert search(lab, replacement, in_stock="true")["total"] == 0
            assert fixed["total"] == 1 and fixed["items"][0]["image_urls"] == product["image_urls"]

            shop.delete(f"admin/products/{product_id}").raise_for_status()
            assert lab.get("serverless/quote", params={"product_id": product_id}).status_code == 404
            product_id = None
            run_job(lab)
            assert search(lab, replacement)["total"] == 0
            print("Catalog edits and removals reached the index; the quote read current stock from the shop")
        finally:
            if product_id is not None:
                shop.delete(f"admin/products/{product_id}").raise_for_status()
            shop.delete(f"categories/{category_id}").raise_for_status()


def test_crm(lab):
    route = "crm/repair-opportunities/controller-drift"
    first = lab.put(route)
    first.raise_for_status()
    second = lab.put(route)
    second.raise_for_status()
    saved = lab.get(route)
    saved.raise_for_status()
    assert first.json() == second.json() == saved.json()
    assert saved.json()["name"] == "PhoenixClub lab: Controller drift"
    assert saved.json()["stage"] != "Unassigned"
    assert lab.put("crm/repair-opportunities/arbitrary-customer").status_code == 422
    print(f"Odoo returned the same saved opportunity (ID {saved.json()['id']}) after both writes and a read")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expect-azurite-failure", action="store_true")
    args = parser.parse_args()
    with httpx.Client(base_url=LAB, timeout=25, trust_env=False) as lab:
        lab.get("health").raise_for_status()
        if args.expect_azurite_failure:
            active = search(lab, "test")["generation"]
            assert active, "Run the successful demo before testing the failure"
            job = run_job(lab, expected="failed")
            assert job["attempts"] == 3 and "Azurite" in job["error"], job
            assert search(lab, "test")["generation"] == active
            print("Three attempts failed and the previous completed generation stayed active")
        else:
            test_catalog(lab)
            test_crm(lab)


if __name__ == "__main__":
    main()
