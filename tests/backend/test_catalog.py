"""Platform management, filtering and pagination on the isolated stack."""
from urllib.parse import parse_qsl, urlsplit
from uuid import uuid4

import httpx
from test_stack import product, BASE


def test_platform_crud_permissions_and_combined_filters(admin):
    name = f'Platform {uuid4()}'
    assert httpx.post(BASE + '/platforms', json={'name': name}).status_code == 401
    created = admin.post('/platforms', json={'name': name})
    assert created.status_code == 200, created.text
    pid = created.json()['id']
    ids = []
    try:
        assert httpx.put(f'{BASE}/platforms/{pid}', json={'name': 'forbidden'}).status_code == 401
        assert httpx.delete(f'{BASE}/platforms/{pid}').status_code == 401
        assert admin.post('/platforms', json={'name': name}).status_code == 409
        assert admin.put(f'/platforms/{pid}', json={'name': '   '}).status_code == 422
        assert admin.put(f'/platforms/{pid}', json={'name': name + ' renamed'}).status_code == 200
        ids.append(product(admin, stock=3, price='100.00', discount_price='60.00', platform_id=pid, is_used='true'))
        ids.append(product(admin, stock=0, price='80.00', platform_id=pid))
        assert admin.delete(f'/platforms/{pid}').status_code == 409
        filtered = admin.get('/products', params={'platform_id': pid, 'min_price': '50.00', 'max_price': '70.00',
                                                  'in_stock': 'true', 'is_used': 'true'})
        assert filtered.status_code == 200, filtered.text
        assert [row['id'] for row in filtered.json()] == ids[:1]
        assert filtered.headers['x-total-count'] == '1'
        assert [row['id'] for row in admin.get('/products', params={'platform_id': pid, 'in_stock': 'false'}).json()] == ids[1:]
        first = admin.get('/products', params={'platform_id': pid, 'page_size': 1})
        second = admin.get('/products', params={'platform_id': pid, 'page_size': 1, 'page': 2})
        assert first.headers['x-total-count'] == '2'
        assert first.json()[0]['id'] != second.json()[0]['id']
        assert admin.get('/products', params={'min_price': '10', 'max_price': '9'}).status_code == 422
        assert admin.get('/products', params={'min_price': '-1'}).status_code == 422
        assert admin.get('/products', params={'platform_id': 0}).status_code == 422
    finally:
        for item in ids:
            assert admin.delete(f'/admin/products/{item}').status_code == 200
        assert admin.delete(f'/platforms/{pid}').status_code == 204
    assert admin.put(f'/platforms/{pid}', json={'name': name}).status_code == 404


def test_offset_pagination_preserves_filters_order_and_total(admin):
    created = admin.post('/platforms', json={'name': f'Pagination {uuid4()}'})
    assert created.status_code == 200, created.text
    platform_id = created.json()['id']
    ids = []
    try:
        category_id = admin.get('/categories').json()[0]['id']
        search = f'Збірка + {uuid4().hex}'
        fields = {'name': search, 'category_id': category_id, 'platform_id': platform_id,
                  'discount_price': '60.00', 'is_used': 'true'}
        for _ in range(5):
            ids.append(product(admin, stock=3, price='100.00', **fields))
        expected = ids[::-1]
        ids.append(product(admin, stock=0, price='100.00', **fields))
        filters = {'q': search, 'category_id': category_id, 'platform_id': platform_id,
                   'min_price': '50.00', 'max_price': '70.00', 'in_stock': 'true', 'is_used': 'true'}

        with httpx.Client(base_url=BASE.removesuffix('/api'), timeout=30) as public:
            legacy = public.get('/api/products', params={**filters, 'page': 2, 'page_size': 2})
            assert legacy.status_code == 200, legacy.text
            assert [row['id'] for row in legacy.json()] == expected[2:4]
            assert legacy.headers['x-total-count'] == '5'

            first = public.get('/api/products', params={**filters, 'skip': 1, 'limit': 2, 'page': 4, 'page_size': 1})
            assert first.status_code == 200, first.text
            assert first.headers['x-total-count'] == '5'
            assert [row['id'] for row in first.json()['items']] == expected[1:3]
            next_link = first.json()['nextLink']
            parsed = urlsplit(next_link)
            assert (parsed.scheme, parsed.netloc, parsed.path) == ('', '', '/api/products')
            assert dict(parse_qsl(parsed.query)) == {key: str(value) for key, value in filters.items()} | {
                'skip': '3', 'limit': '2',
            }

            last = public.get(next_link)
            assert last.status_code == 200, last.text
            assert last.headers['x-total-count'] == '5'
            assert [row['id'] for row in last.json()['items']] == expected[3:]
            assert last.json()['nextLink'] is None

            empty = public.get('/api/products', params={**filters, 'skip': 7})
            assert empty.status_code == 200, empty.text
            assert empty.headers['x-total-count'] == '5'
            assert empty.json() == {'items': [], 'nextLink': None}
    finally:
        for item in ids:
            assert admin.delete(f'/admin/products/{item}').status_code == 200
        assert admin.delete(f'/platforms/{platform_id}').status_code == 204


def test_offset_pagination_validates_bounds():
    for params in ({'skip': -1}, {'skip': 2**63}, {'skip': '1.5'}, {'limit': 0}, {'limit': 101}):
        response = httpx.get(BASE + '/products', params=params)
        assert response.status_code == 422, response.text
