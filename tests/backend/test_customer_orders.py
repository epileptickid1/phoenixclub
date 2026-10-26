from uuid import uuid4
from test_accounts import customer
from test_stack import admin, product


def body(client, product_id):
    return {'first_name': 'Order', 'last_name': 'Recipient', 'phone': '+380671234567', 'email': 'order@example.com',
            'items': [{'product_id': product_id, 'quantity': 1}], 'delivery_method': 'test-branch',
            'delivery_city': 'Test city', 'delivery_destination': 'Test branch', 'payment_method': 'test-manual',
            'options_revision': client.get('/checkout/options').json()['revision']}


def test_owned_orders_snapshots_prices_retries_and_cancel(admin):
    item = product(admin, stock=3)
    with customer() as first, customer() as second:
        payload = body(first, item)
        key = str(uuid4())
        headers = {'Idempotency-Key': key}
        invalid = {**payload, 'expected_total': '1.00'}
        assert first.post('/orders', json=invalid, headers=headers).status_code == 409
        assert admin.get(f'/products/{item}').json()['stock'] == 3
        quote = first.post('/checkout/quote', json=payload)
        assert quote.status_code == 200, quote.text
        payload['expected_total'] = quote.json()['total_amount']
        created = first.post('/orders', json=payload, headers=headers)
        assert created.status_code == 200, created.text
        oid = created.json()['order_id']
        assert second.get(f'/account/orders/{oid}').status_code == 404
        assert second.post(f'/account/orders/{oid}/cancel').status_code == 404
        assert second.post('/orders', json=payload, headers=headers).status_code == 409
        assert first.post('/orders', json=payload, headers=headers).json()['order_id'] == oid
        snapshot = first.get(f'/account/orders/{oid}').json()
        assert snapshot['payment_status'] == 'unpaid'
        assert snapshot['delivery']['destination'] == 'Test branch'
        assert first.patch('/account/me', json={'first_name': 'Changed', 'last_name': 'Profile', 'phone': ''}).status_code == 200
        assert admin.put(f'/admin/products/{item}', json={'name': 'Renamed later', 'price': '90.00'}).status_code == 200
        saved = first.get(f'/account/orders/{oid}').json()
        assert saved['contact']['first_name'] == 'Order'
        assert saved['items'] == snapshot['items']
        assert first.post(f'/account/orders/{oid}/cancel').status_code == 200
        assert first.post(f'/account/orders/{oid}/cancel').status_code == 200
        assert admin.get(f'/products/{item}').json()['stock'] == 3
        history = first.get(f'/account/orders/{oid}').json()['history']
        assert len(history) == 2
        created = first.post('/orders', json=body(first, item), headers={'Idempotency-Key': str(uuid4())})
        assert created.status_code == 200, created.text
        oid = created.json()['order_id']
        for status in ['підтверджено', 'відправлено']:
            assert admin.put(f'/admin/orders/{oid}/status', json={'status': status}).status_code == 200
        assert first.post(f'/account/orders/{oid}/cancel').status_code == 409
        assert admin.put(f'/admin/orders/{oid}/status', json={'status': 'скасовано'}).status_code == 409
        assert first.get(f'/account/orders/{oid}').json()['payment_status'] == 'unpaid'
