"""HTTP integration tests against the isolated Docker/PostgreSQL stack.

Run create_env.py, then Compose with --env-file .envs/test.env -p phoenixclub-check.
These tests create shop records in that disposable database.
"""
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4
import io

import httpx
import pytest
from PIL import Image
from test_accounts import customer

BASE = 'http://127.0.0.1:18080/api'
ORDER_COOKIES = {}
ORDER_HEADERS = {}
OPTIONS_REVISION = ''


@pytest.fixture(scope='module', autouse=True)
def checkout_account():
    global ORDER_COOKIES, ORDER_HEADERS, OPTIONS_REVISION
    with customer() as client:
        ORDER_COOKIES = dict(client.cookies)
        ORDER_HEADERS = {'X-CSRF-Token': client.headers['X-CSRF-Token']}
        OPTIONS_REVISION = client.get('/checkout/options').json()['revision']
        yield


def product(admin, stock=1, price='12.50', **extra):
    category = admin.get('/categories').json()[0]['id']
    response = admin.post('/admin/products', data={
        'name': f'Тест {uuid4()}', 'category_id': category, 'price': price, 'stock': stock, **extra})
    assert response.status_code == 200, response.text
    return response.json()['product_id']


def payload(product_id, quantity=1):
    return {'first_name': 'Олена', 'last_name': 'Тест', 'phone': '+380 (67) 123-45-67',
            'email': 'test@example.com', 'items': [{'product_id': product_id, 'quantity': quantity}],
            'delivery_method': 'test-branch', 'delivery_city': 'Test city', 'delivery_destination': 'Test branch',
            'payment_method': 'test-manual', 'options_revision': OPTIONS_REVISION}


def order(body, key=None):
    return httpx.post(BASE + '/orders', json=body,
                      headers={**ORDER_HEADERS, 'Idempotency-Key': key or str(uuid4())}, cookies=ORDER_COOKIES, timeout=30)


def test_health_auth_and_proxy(admin):
    assert admin.get('/health').json() == {'status': 'ok'}
    assert httpx.get(BASE + '/admin/orders').status_code == 401
    assert httpx.delete(BASE + '/admin/products/1').status_code == 401
    response = httpx.get('http://127.0.0.1:18080/product/not-available')
    assert response.status_code == 404 and 'Товар не знайдено' in response.text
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


@pytest.mark.parametrize('image_format, filename, extension, content_type', [
    ('PNG', 'real.png', '.png', 'image/png'),
    ('WEBP', 'downloaded.png', '.webp', 'image/webp'),
])
def test_upload_validation_serving_and_cleanup(admin, image_format, filename, extension, content_type):
    category = admin.get('/categories').json()[0]['id']
    data = {'name': 'Image test', 'category_id': category, 'price': '1'}
    bad = admin.post('/admin/products', data=data, files={'images': ('fake.png', b'not an image', 'image/png')})
    assert bad.status_code == 422
    image = io.BytesIO()
    Image.new('RGB', (10, 10), 'red').save(image, format=image_format)
    good = admin.post('/admin/products', data=data, files={'images': (filename, image.getvalue(), 'image/png')})
    assert good.status_code == 200, good.text
    item = good.json()['product_id']
    url = admin.get(f'/products/{item}').json()['main_image_url']
    assert url.endswith(extension)
    served = httpx.get('http://127.0.0.1:18080' + url)
    assert served.status_code == 200
    assert served.headers['content-type'] == content_type
    assert admin.delete(f'/admin/products/{item}').status_code == 200
    assert httpx.get('http://127.0.0.1:18080' + url).status_code == 404


def test_category_management_and_complete_product_fields(admin):
    name = 'Category ' + uuid4().hex
    created = admin.post('/categories', json={'name': '  ' + name + '  '})
    assert created.status_code == 200, created.text
    category = created.json()['id']
    item = None
    try:
        assert created.json()['name'] == name
        assert httpx.put(BASE + f'/categories/{category}', json={'name': 'forbidden'}).status_code == 401
        assert httpx.delete(BASE + f'/categories/{category}').status_code == 401
        assert admin.put(f'/categories/{category}', json={'name': ' '}).status_code == 422
        assert admin.put(f'/categories/{category}', json={'name': name + ' renamed'}).status_code == 200
        assert admin.post('/categories', json={'name': name + ' renamed'}).status_code == 409
        platform = admin.get('/platforms').json()[0]['id']
        data = {'name': 'Full product', 'category_id': category, 'platform_id': platform,
                'price': '20.00', 'discount_price': '0', 'stock': 7, 'is_used': True,
                'description': 'Description', 'specifications': 'Specs'}
        response = admin.post('/admin/products', data=data)
        assert response.status_code == 200, response.text
        item = response.json()['product_id']
        saved = admin.get(f'/products/{item}').json()
        assert saved['stock'] == 7 and saved['platform_id'] == platform and saved['is_used'] is True
        assert saved['description'] == 'Description' and saved['specifications'] == 'Specs'
        assert float(saved['discount_price']) == 0 and saved['created_at']
        assert admin.delete(f'/categories/{category}').status_code == 409
        assert admin.put(f'/admin/products/{item}', json={'stock': -1}).status_code == 422
        assert admin.put(f'/admin/products/{item}', json={'stock': 0, 'platform_id': None, 'specifications': 'Updated'}).status_code == 200
        updated = admin.get(f'/products/{item}').json()
        assert updated['stock'] == 0 and updated['platform_id'] is None and updated['specifications'] == 'Updated'
    finally:
        if item: assert admin.delete(f'/admin/products/{item}').status_code == 200
        assert admin.delete(f'/categories/{category}').status_code == 204
    assert not any(c['id'] == category for c in admin.get('/categories').json())


def test_order_status_summary_counts_all_orders_for_staff(admin):
    endpoint = '/admin/order-status-summary'
    assert httpx.get(BASE + endpoint, timeout=30).status_code == 401
    assert httpx.get(BASE + endpoint, cookies=ORDER_COOKIES, headers=ORDER_HEADERS, timeout=30).status_code == 401

    before = admin.get(endpoint)
    assert before.status_code == 200, before.text
    baseline = before.json()
    expected = {row['status']: row['count'] for row in baseline['by_status']}
    assert set(expected) == {'новий', 'підтверджено', 'відправлено', 'виконано', 'скасовано'}
    assert sum(expected.values()) == baseline['total']

    # Make the result span more than the default page, even on a clean stack.
    added = max(3, 21 - baseline['total'])
    item = product(admin, stock=added * 2)
    order_ids = []
    for _ in range(added):
        created = order(payload(item, quantity=2))
        assert created.status_code == 200, created.text
        order_ids.append(created.json()['order_id'])
    for order_id, new_status in zip(order_ids, ['підтверджено', 'підтверджено', 'скасовано']):
        response = admin.put(f'/admin/orders/{order_id}/status', json={'status': new_status})
        assert response.status_code == 200, response.text
        assert admin.get(f'/admin/orders/{order_id}').json()['payment_status'] == 'unpaid'
        expected[new_status] += 1
    expected['новий'] += added - 3

    summary = admin.get(endpoint)
    assert summary.status_code == 200, summary.text
    assert summary.headers['cache-control'] == 'no-store'
    assert summary.json() == {
        'total': baseline['total'] + added,
        'by_status': [{'status': status, 'count': count} for status, count in expected.items()],
    }
    first_page = admin.get('/admin/orders')
    assert first_page.status_code == 200, first_page.text
    assert summary.json()['total'] == int(first_page.headers['x-total-count']) > len(first_page.json())

    # A newer cancelled order must not displace confirmed orders from the filtered pages.
    for page, order_id in enumerate(reversed(order_ids[:2]), start=1):
        filtered = admin.get('/admin/orders', params={'page': page, 'page_size': 1, 'status': 'підтверджено'})
        assert filtered.status_code == 200, filtered.text
        assert int(filtered.headers['x-total-count']) == expected['підтверджено']
        assert [(row['id'], row['status']) for row in filtered.json()] == [(order_id, 'підтверджено')]


def test_admin_order_search_finds_older_orders_by_each_field(admin):
    endpoint = '/admin/orders/search'
    item = product(admin, stock=2)
    contact_email = f'recipient_{uuid4().hex}@example.com'
    contact_digits = f'{uuid4().int % 10**9:09d}'
    profile_digits = f'{uuid4().int % 10**9:09d}'
    with customer() as buyer:
        profile_email = buyer.get('/account/me').json()['email']
        profile_phone = f'+380 ({profile_digits[:2]}) {profile_digits[2:]}'
        assert buyer.patch('/account/me', json={
            'first_name': 'Олена', 'last_name': 'Тест', 'phone': profile_phone,
        }).status_code == 200
        assert buyer.post(endpoint, json={'email': contact_email}).status_code == 401
        created = buyer.post('/orders', headers={'Idempotency-Key': str(uuid4())}, json={
            **payload(item), 'phone': '+380' + contact_digits, 'email': contact_email,
        })
        assert created.status_code == 200, created.text
        target_id = created.json()['order_id']

    newer = order(payload(item))
    assert newer.status_code == 200, newer.text
    first = admin.get('/admin/orders', params={'page_size': 1}).json()[0]
    second = admin.get('/admin/orders', params={'page': 2, 'page_size': 1}).json()[0]
    assert first['id'] == newer.json()['order_id']
    assert second['id'] == target_id

    for filters in (
        {'order_id': target_id},
        {'created_from': second['created_at'], 'created_before': first['created_at']},
        {'phone': f'({contact_digits[:2]}) {contact_digits[2:]}'},
        {'phone': profile_digits},
        {'email': contact_email.upper()},
        {'email': profile_email},
    ):
        result = admin.post(endpoint, json={'page_size': 1, **filters})
        assert result.status_code == 200, result.text
        assert result.headers['x-total-count'] == '1'
        assert [row['id'] for row in result.json()] == [target_id]

    for filters in ({'status': 'відправлено'}, {'email': '%'}):
        empty = admin.post(endpoint, json={'order_id': target_id, **filters})
        assert empty.status_code == 200, empty.text
        assert empty.headers['x-total-count'] == '0'
        assert empty.json() == []
