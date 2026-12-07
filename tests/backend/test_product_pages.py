import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from xml.etree import ElementTree

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'backend'))
from app import product_pages
from app.schemas import ProductResponse


@pytest.fixture
def shop(monkeypatch):
    monkeypatch.setattr(product_pages, 'PUBLIC_URL', 'https://shop.example')
    app = FastAPI()
    app.include_router(product_pages.router)
    app.dependency_overrides[product_pages.get_db] = lambda: None
    with TestClient(app, base_url='https://preview.example') as client:
        yield client, app.dependency_overrides


def test_product_html_escapes_content_and_uses_configured_canonical(shop, monkeypatch):
    client, _ = shop
    name = 'Контролер «Phoenix» & <em>Special</em>'
    description = 'До комплекту входить </script><em>кабель</em>.'
    product = ProductResponse(id=42, name=name, description=description, specifications='<em>USB</em>',
                              price='10.00', discount_price='0.00', stock=0, is_used=True, category_id=1,
                              created_at=datetime(2026, 11, 1, tzinfo=timezone.utc), images=[],
                              main_image_url='/static/uploads/photo.webp')

    async def find_product(_, product_id):
        assert product_id == product.id
        return product

    monkeypatch.setattr(product_pages, 'load_product', find_product)
    response = client.get('/product/42/?source=share', headers={'Host': 'untrusted.example'})
    assert response.status_code == 200
    assert response.headers['content-type'].startswith('text/html')
    assert '<h1>Контролер «Phoenix» &amp; &lt;em&gt;Special&lt;/em&gt;</h1>' in response.text
    assert '<p>&lt;em&gt;USB&lt;/em&gt;</p>' in response.text
    assert '<em>' not in response.text
    assert 'untrusted.example' not in response.text
    assert '<link rel="canonical" href="https://shop.example/product/42"' in response.text
    assert 'src="/static/uploads/photo.webp"' in response.text
    assert '<strong>0.00 ₴</strong>' in response.text
    assert 'Немає в наявності' in response.text
    assert 'href="/account?section=chat"' in response.text
    structured = json.loads(re.search(r'type="application/ld\+json" data-product-head>(.*?)</script>', response.text)[1])
    assert structured['description'] == description
    assert structured['image'] == ['https://shop.example/static/uploads/photo.webp']
    assert structured['offers'] == {
        '@type': 'Offer', 'url': 'https://shop.example/product/42', 'price': '0.00', 'priceCurrency': 'UAH',
        'availability': 'https://schema.org/OutOfStock', 'itemCondition': 'https://schema.org/UsedCondition',
    }
    state = json.loads(re.search(r'id="shop-product-data">(.*?)</script>', response.text)[1])
    assert state['product']['name'] == name
    assert state['product']['description'] == description
    assert state['metadata']['structured'] == structured

    head = client.head('/product/42')
    assert head.status_code == 200
    assert head.content == b''


def test_missing_product_returns_html_404_without_mounting_the_store(shop, monkeypatch):
    client, _ = shop
    checked = []

    async def find_product(_, product_id):
        checked.append(product_id)
        return None

    monkeypatch.setattr(product_pages, 'load_product', find_product)
    for id_ in ('missing', '0', '2147483648', '42'):
        response = client.get(f'/product/{id_}')
        assert response.status_code == 404
        assert response.headers['cache-control'] == 'no-store'
        assert '<h1>Товар не знайдено</h1>' in response.text
        assert '<meta name="robots" content="noindex"' in response.text
        assert 'shop.js' not in response.text
    assert checked == [42]


def test_sitemap_pages_list_configured_urls_only(shop, monkeypatch):
    client, overrides = shop
    monkeypatch.setattr(product_pages, 'SITEMAP_SIZE', 2)
    rows = iter([[3, 4, 7], [7], [3, 4], [7]])

    class Catalog:
        async def scalars(self, _):
            return next(rows)

    overrides[product_pages.get_db] = Catalog

    def locations(path):
        response = client.get(path)
        assert response.status_code == 200
        assert response.headers['content-type'] == 'application/xml'
        return [node.text for node in ElementTree.fromstring(response.content).findall('.//{*}loc')]

    assert locations('/sitemap.xml') == ['https://shop.example/sitemap/0.xml', 'https://shop.example/sitemap/4.xml']
    assert locations('/sitemap/0.xml') == ['https://shop.example/', 'https://shop.example/product/3',
                                          'https://shop.example/product/4']
    assert locations('/sitemap/4.xml') == ['https://shop.example/product/7']
    assert 'Sitemap: https://shop.example/sitemap.xml' in client.get('/robots.txt').text
