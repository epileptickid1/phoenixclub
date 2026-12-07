from decimal import Decimal

import httpx
from test_accounts import BASE
from test_stack import product


def test_server_bulk_prices_preview_stale_atomic_and_retry(admin):
    first = product(admin, stock=5, price='20.00', discount_price='10.10')
    second = product(admin, price='11.11')
    path = '/admin/prices'
    body = {'ids': [second, first], 'percent': '-10.00'}
    try:
        assert httpx.post(BASE + path + '/preview', json=body).status_code == 401
        def preview():
            return admin.post(path + '/preview', json=body).raise_for_status().json()
        quote = preview()
        assert [row['after'] for row in quote['items']] == [['18.00', '9.09'], ['10.00', None]]
        def change(item, **fields):
            admin.put(f'/admin/products/{item}', json=fields).raise_for_status()
        def apply(quote):
            return admin.post(path + '/apply', json={'preview': quote['preview']})
        change(second, price='10.50')
        assert apply(quote).status_code == 409
        assert Decimal(admin.get(f'/products/{first}').json()['price']) == Decimal('20.00')
        quote = preview()
        change(first, stock=3)
        assert apply(quote).status_code == 200
        assert apply(quote).status_code == 200
        row = admin.get(f'/products/{first}').json()
        assert (Decimal(row['price']), Decimal(row['discount_price']), row['stock']) == (18, Decimal('9.09'), 3)
        assert admin.post(path + '/preview', json={**body, 'percent': '-101'}).status_code == 422
        assert admin.post(path + '/apply', json={'preview': 'expired'}).status_code == 409
    finally:
        for item in (first, second):
            admin.delete(f'/admin/products/{item}').raise_for_status()
