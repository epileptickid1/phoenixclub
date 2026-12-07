"""An AWS Lambda handler for an API Gateway HTTP API v2 event."""

import json
import os
import re
from decimal import Decimal, InvalidOperation
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, build_opener

TEST_ORIGIN = "http://phoenixclub-check-frontend-1"


class DisallowRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def response(status: int, body: dict) -> dict:
    return {
        "statusCode": status,
        "headers": {"content-type": "application/json", "cache-control": "no-store"},
        "body": json.dumps(body),
    }


def quote(event, context):
    if event.get("version") != "2.0" or event.get("routeKey") != "GET /quote":
        return response(404, {"detail": "Unknown API Gateway route"})
    query = event.get("queryStringParameters") or {}
    product_id = query.get("product_id", "")
    quantity = query.get("quantity", "")
    if (
        not isinstance(product_id, str) or not re.fullmatch(r"[1-9][0-9]{0,9}", product_id)
        or int(product_id) > 2147483647
        or not isinstance(quantity, str) or not re.fullmatch(r"[1-9][0-9]?", quantity)
    ):
        return response(422, {"detail": "Use a positive product_id and a quantity from 1 to 99"})
    if os.environ.get("CATALOG_ORIGIN") != TEST_ORIGIN:
        return response(503, {"detail": "The isolated catalog origin is required"})

    try:
        http = build_opener(ProxyHandler({}), DisallowRedirects())
        with http.open(f"{TEST_ORIGIN}/api/products/{product_id}", timeout=5) as catalog:
            product = json.load(catalog)
        stock = int(product["stock"])
        effective = product["discount_price"]
        price = Decimal(product["price"] if effective is None else effective)
    except HTTPError as error:
        if error.code == 404:
            return response(404, {"detail": "Product not found"})
        return response(503, {"detail": "The test catalog is unavailable"})
    except (ValueError, KeyError, TypeError, InvalidOperation, URLError, TimeoutError):
        return response(503, {"detail": "The test catalog is unavailable"})

    count = int(quantity)
    if count > stock:
        return response(409, {"detail": "Requested quantity exceeds stock", "available": stock})
    return response(200, {
        "product_id": int(product_id),
        "quantity": count,
        "unit_price": f"{price:.2f}",
        "total": f"{price * count:.2f}",
        "currency": "UAH",
    })
