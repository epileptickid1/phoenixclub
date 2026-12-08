"""Staff audit events written through the isolated shop's normal API."""
from uuid import uuid4

import httpx

from test_accounts import BASE, STAFF_COOKIE, customer
from test_customer_orders import body as order_body
from test_product_gallery import edit as edit_gallery, photo
from test_stack import product


def audit(admin, **params):
    response = admin.get('/admin/audit', params=params)
    response.raise_for_status()
    assert response.headers['cache-control'] == 'no-store'
    return response.json()['items']


def test_catalog_audit_distinguishes_changes_from_retries_and_rejections(admin):
    actor = admin.get('/admin/session').raise_for_status().json()['username']
    name = f'Audit {uuid4().hex}'
    for resource, endpoint in [('category', '/categories'), ('platform', '/platforms')]:
        created = admin.post(endpoint, json={'name': name}).raise_for_status().json()
        path = f'{endpoint}/{created["id"]}'
        assert admin.post(endpoint, json={'name': name}).status_code == 409
        for _ in range(2):
            admin.put(path, json={'name': name + ' edited'}).raise_for_status()
        admin.delete(path).raise_for_status()
        events = audit(admin, resource=resource, search=name)
        assert [row['action'] for row in events] == ['deleted', 'updated', 'published']
        assert {row['actor'] for row in events} == {actor}
        assert {row['resource_id'] for row in events} == {str(created['id'])}
        assert events[1]['changes'] == {'name': [name, name + ' edited']}

    ident = product(admin)
    item = f'/admin/products/{ident}'
    original = admin.get(f'/products/{ident}').raise_for_status().json()
    admin.put(item, json={'price': '45.50'}).raise_for_status()
    assert admin.put(item, json={'price': None}).status_code == 422
    photo_id = edit_gallery(admin, item + '/images', [], main_upload=0, files=[photo()]).raise_for_status().json()['images'][0]['id']
    current = admin.get(f'/products/{ident}').raise_for_status().json()['images']
    edit_gallery(admin, item + '/images', current).raise_for_status()
    admin.delete(item).raise_for_status()

    gallery = audit(admin, resource='gallery', search=original['name'])
    assert [row['changes']['photos'] for row in gallery] == [[[photo_id], []], [[], [photo_id]]]
    assert {row['resource_id'] for row in gallery} == {str(ident)}
    events = audit(admin, resource='product', search=original['name'])
    assert [row['action'] for row in events] == ['deleted', 'updated', 'published']
    assert {row['resource_id'] for row in events} == {str(ident)}
    assert events[1]['changes']['price'] == [str(original['price']), '45.50']


def test_customer_activity_and_statuses_record_actor_without_changing_permissions(admin):
    assert httpx.get(BASE + '/admin/audit').status_code == 401
    actor = admin.get('/admin/session').raise_for_status().json()['username']
    with customer() as buyer:
        account = buyer.get('/account/me').raise_for_status().json()
        ident = account['id']
        email = account['email']
        assert buyer.get('/admin/audit').status_code == 401
        assert not audit(admin, action='customer_signed_in', search=email)

        buyer.cookies.set(STAFF_COOKIE, 'invalid', path='/api')
        credentials = {'username': email, 'password': 'Test-customer-password-123!'}
        buyer.post('/account/login', data=credentials).raise_for_status()
        assert not audit(admin, action='customer_signed_in', search=email)
        buyer.cookies.set(STAFF_COOKIE, admin.headers['Authorization'].removeprefix('Bearer '), path='/api')
        assert buyer.post('/account/login', data={**credentials, 'password': 'wrong'}).status_code == 400
        buyer.post('/account/login', data=credentials).raise_for_status()
        buyer.cookies.delete(STAFF_COOKIE)
        assert buyer.get('/admin/audit').status_code == 401
        admin.get(f'/admin/customers/{ident}').raise_for_status()
        admin.get(f'/admin/conversations/{ident}').raise_for_status()
        message_text = f'Message text excluded from audit {uuid4().hex}'
        message = admin.post(f'/admin/conversations/{ident}', json={'body': message_text}).raise_for_status().json()

        repair = buyer.post('/account/repairs', json={'device_name': 'Audit fixture',
                            'issue_description': 'Test device'}).raise_for_status().json()
        repair_path = f'/admin/repairs/{repair["id"]}'
        accepted = admin.patch(repair_path, json={'revision': repair['revision'], 'status': 'accepted',
                               'estimated_cost': '30.00'}).raise_for_status().json()
        revised = admin.patch(repair_path + '/quote', json={'revision': accepted['revision'],
                              'estimated_cost': '40.00', 'note': 'Test quote'}).raise_for_status().json()
        override = {'revision': revised['revision'], 'status': 'under_repair', 'note': 'Test correction'}
        admin.patch(repair_path + '/status-override', json=override).raise_for_status()
        assert admin.patch(repair_path + '/status-override', json=override).status_code == 409
        history = admin.get(repair_path).raise_for_status().json()['history']
        assert history[-1]['actor'] == f'admin:{actor}'
        assert history[-1]['status'] == 'under_repair'
        customer_history = buyer.get(f'/account/repairs/{repair["id"]}').raise_for_status().json()['history']
        assert customer_history[-1]['actor'] == 'Магазин'

        item = product(admin, stock=2)
        order = buyer.post('/orders', json=order_body(buyer, item),
                           headers={'Idempotency-Key': str(uuid4())}).raise_for_status().json()
        order_path = f'/admin/orders/{order["order_id"]}'
        admin.get(order_path).raise_for_status()
        for _ in range(2):
            admin.put(order_path + '/status', json={'status': 'підтверджено'}).raise_for_status()
        admin.patch(f'/admin/customers/{ident}/access', json={'expected_active': True, 'active': False,
                    'reason': 'Audit test'}).raise_for_status()

    events = audit(admin, search=email)
    assert all(row['account_id'] == ident and row['account_email'] == email and row['actor'] == actor for row in events)
    assert message_text not in str(events)
    assert sum(row['action'] == 'customer_signed_in' for row in events) == 1
    assert sum(row['action'] == 'message_sent' and row['resource_id'] == str(message['id']) for row in events) == 1
    assert any(row['action'] == 'viewed' and row['resource_type'] == 'account' for row in events)
    assert any(row['changes'] == {'is_active': [True, False]} for row in events)
    order_updates = [row['changes'] for row in events if row['resource_type'] == 'order' and row['action'] == 'status_changed']
    assert order_updates == [{'status': ['новий', 'підтверджено']}]
    repair_updates = [row for row in events if row['resource_type'] == 'repair' and row['changes']]
    assert [row['action'] for row in repair_updates] == ['status_overridden', 'updated', 'status_changed']
    assert repair_updates[0]['changes']['status'] == ['accepted', 'under_repair']
    assert repair_updates[1]['changes']['estimated_cost'] == ['30.00', '40.00']
    assert repair_updates[2]['changes']['status'] == ['under_review', 'accepted']
