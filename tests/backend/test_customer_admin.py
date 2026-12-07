from test_accounts import CUSTOMER_COOKIE, customer


def test_customer_access_management_revokes_sessions_and_preserves_records(admin):
    # Staff credentials are not a customer identity and cannot impersonate one.
    assert admin.get('/account/me').status_code == 401
    assert admin.get('/account/orders').status_code == 401
    assert admin.get('/account/repairs').status_code == 401
    with customer() as client:
        identity = client.get('/account/me').json()
        path = f'/admin/customers/{identity["id"]}'
        assert client.get('/admin/customers').status_code == 401
        assert client.get(path).status_code == 401
        assert client.post('/account/chat', json={'body': 'Keep this conversation'}).status_code == 201
        cookie = client.cookies[CUSTOMER_COOKIE]
        response = admin.get('/admin/customers', params={'q': identity['email']})
        assert len(response.json()) == 1
        assert 'hashed_password' not in response.text
        body = {'active': False, 'expected_active': True, 'reason': 'Test moderation'}
        assert client.patch(path + '/access', json=body).status_code == 401
        assert admin.patch(path + '/access', json={**body, 'reason': '  '}).status_code == 422
        assert admin.patch(path + '/access', json=body).status_code == 200
        assert client.get('/account/me').status_code == 401
        assert client.get('/account/chat').status_code == 401
        assert client.post('/account/login', data={'username': identity['email'], 'password': 'Test-customer-password-123!'}).status_code == 400
        assert admin.patch(path + '/access', json=body).status_code == 409
        assert admin.patch(path + '/access', json={'active': True, 'expected_active': False, 'reason': 'Access restored'}).status_code == 200
        assert client.get('/account/me', cookies={CUSTOMER_COOKIE: cookie}).status_code == 401
        details = admin.get(path).json()
        assert len(details['history']) == 2
        assert admin.get(f'/admin/conversations/{identity["id"]}').json()['messages'][0]['body'] == 'Keep this conversation'
        assert details['is_active'] is True
        assert client.post('/account/login', data={'username': identity['email'], 'password': 'Test-customer-password-123!'}).status_code == 204
        assert client.get('/account/me').json()['is_superuser'] is False
        assert client.get('/admin/customers').status_code == 401
