"""HTTP integration tests against the isolated Docker/PostgreSQL stack.

Run create_env.py, then Compose with --env-file .env.test -p phoenixclub-check.
These tests create shop records in that disposable database.
"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4
import io

import httpx
import pytest
from dotenv import dotenv_values
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
CONFIG = dotenv_values(ROOT / '.env.test')
BASE = 'http://127.0.0.1:18080/api'


@pytest.fixture(scope='module')
def admin():
    with httpx.Client(base_url=BASE, timeout=30) as client:
        response = client.post('/auth/login', json={
            'username': CONFIG['ADMIN_USERNAME'], 'password': CONFIG['TEST_ADMIN_PASSWORD']})
        assert response.status_code == 200, response.text
        client.headers['Authorization'] = 'Bearer ' + response.json()['access_token']
        yield client


def product(admin, stock=1, price='12.50', **extra):
    category = admin.get('/categories').json()[0]['id']
    response = admin.post('/admin/products', data={
        'name': f'Тест {uuid4()}', 'category_id': category, 'price': price, 'stock': stock, **extra})
    assert response.status_code == 200, response.text
    return response.json()['product_id']


def payload(product_id, quantity=1):
    return {'first_name': 'Олена', 'last_name': 'Тест', 'phone': '+380 (67) 123-45-67',
            'email': 'test@example.com', 'items': [{'product_id': product_id, 'quantity': quantity}]}


def order(body, key=None):
    return httpx.post(BASE + '/orders', json=body,
                      headers={'Idempotency-Key': key or str(uuid4())}, timeout=30)


def test_health_auth_and_proxy(admin):
    assert admin.get('/health').json() == {'status': 'ok'}
    assert httpx.get(BASE + '/admin/orders').status_code == 401
    assert httpx.delete(BASE + '/admin/products/1').status_code == 401
    response = httpx.get('http://127.0.0.1:18080/product/123')
    assert response.status_code == 200 and '<div id="app">' in response.text
    assert response.headers['x-content-type-options'] == 'nosniff'
    assert admin.get('/categories', headers={'Origin': 'https://untrusted.example'}).headers.get('access-control-allow-origin') is None


@pytest.mark.parametrize('quantity', [0, -1, 101])
def test_invalid_quantity_rejected(quantity):
    assert order(payload(1, quantity)).status_code == 422


def test_invalid_products_and_contacts(admin):
    category = admin.get('/categories').json()[0]['id']
    assert admin.post('/admin/products', data={'name': 'bad', 'category_id': category, 'price': '-1'}).status_code == 422
    item = product(admin)
    assert admin.put(f'/admin/products/{item}', json={'price': None}).status_code == 422
    assert admin.put(f'/admin/products/{item}', json={'discount_price': 999}).status_code == 422
    assert admin.put(f'/admin/products/{item}', json={'category_id': 2147483647}).status_code == 409
    body = payload(item)
    body['phone'] = 'bad'
    assert order(body).status_code == 422


def test_inventory_retry_cancellation_and_delete(admin):
    item = product(admin, stock=2)
    body = payload(item, 2)
    key = str(uuid4())
    created = order(body, key)
    assert created.status_code == 200, created.text
    assert created.json()['total_amount'] == '25.00'
    retried = order(body, key)
    assert retried.json()['order_id'] == created.json()['order_id']
    assert admin.get(f'/products/{item}').json()['stock'] == 0
    assert order(payload(item), key).status_code == 409
    assert order(payload(item)).status_code == 409
    assert admin.delete(f'/admin/products/{item}').status_code == 409
    oid = created.json()['order_id']
    assert admin.put(f'/admin/orders/{oid}/status', json={'status': 'invented'}).status_code == 422
    assert admin.put(f'/admin/orders/{oid}/status', json={'status': 'виконано'}).status_code == 409
    for _ in range(2):
        assert admin.put(f'/admin/orders/{oid}/status', json={'status': 'скасовано'}).status_code == 200
    assert admin.get(f'/products/{item}').json()['stock'] == 2
    assert admin.put(f'/admin/orders/{oid}/status', json={'status': 'новий'}).status_code == 409


def test_last_unit_concurrency(admin):
    item = product(admin)
    with ThreadPoolExecutor(2) as pool:
        responses = list(pool.map(lambda _: order(payload(item)), range(2)))
    assert sorted(r.status_code for r in responses) == [200, 409]
    assert admin.get(f'/products/{item}').json()['stock'] == 0


def test_concurrent_retry_only_reserves_once(admin):
    item = product(admin, stock=2)
    key = str(uuid4())
    with ThreadPoolExecutor(2) as pool:
        responses = list(pool.map(lambda _: order(payload(item), key), range(2)))
    assert all(r.status_code == 200 for r in responses), [r.text for r in responses]
    assert responses[0].json()['order_id'] == responses[1].json()['order_id']
    assert admin.get(f'/products/{item}').json()['stock'] == 1


def test_atomic_rollback_and_duplicate_lines(admin):
    first = product(admin)
    second = product(admin, stock=0)
    body = payload(first)
    body['items'].append({'product_id': second, 'quantity': 1})
    assert order(body).status_code == 409
    assert admin.get(f'/products/{first}').json()['stock'] == 1
    body['items'] = [{'product_id': first, 'quantity': 1}] * 2
    assert order(body).status_code == 409
    assert admin.get(f'/products/{first}').json()['stock'] == 1


def test_contact_snapshot_and_zero_discount(admin):
    item = product(admin, stock=2, discount_price='0')
    first = order(payload(item))
    body = payload(item)
    body['first_name'] = 'Інше ім’я'
    second = order(body)
    assert first.status_code == second.status_code == 200
    assert first.json()['total_amount'] == '0.00'
    orders = admin.get('/admin/orders', params={'page_size': 100}).json()
    a = next(o for o in orders if o['id'] == first.json()['order_id'])
    b = next(o for o in orders if o['id'] == second.json()['order_id'])
    assert a['customer_id'] != b['customer_id']
    assert a['customer_name'] == 'Олена Тест'
    assert b['customer_name'] == 'Інше ім’я Тест'


def test_pagination(admin):
    for _ in range(21):
        product(admin)
    first = admin.get('/products', params={'page_size': 20})
    second = admin.get('/products', params={'page': 2, 'page_size': 20})
    assert int(first.headers['x-total-count']) > 20
    assert len(first.json()) == 20 and second.json()
    assert not ({p['id'] for p in first.json()} & {p['id'] for p in second.json()})
    assert admin.get('/products', params={'page': 0}).status_code == 422
    assert 'x-total-count' in admin.get('/admin/orders').headers


def test_upload_validation_serving_and_cleanup(admin):
    category = admin.get('/categories').json()[0]['id']
    data = {'name': 'Image test', 'category_id': category, 'price': '1'}
    bad = admin.post('/admin/products', data=data, files={'images': ('fake.png', b'not an image', 'image/png')})
    assert bad.status_code == 422
    image = io.BytesIO()
    Image.new('RGB', (10, 10), 'red').save(image, format='PNG')
    good = admin.post('/admin/products', data=data, files={'images': ('real.png', image.getvalue(), 'image/png')})
    assert good.status_code == 200, good.text
    item = good.json()['product_id']
    url = admin.get(f'/products/{item}').json()['main_image_url']
    assert httpx.get('http://127.0.0.1:18080' + url).status_code == 200
    assert admin.delete(f'/admin/products/{item}').status_code == 200
    assert httpx.get('http://127.0.0.1:18080' + url).status_code == 404
