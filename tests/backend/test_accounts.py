"""Customer sessions against the isolated stack; never the shop database."""
from uuid import uuid4
from contextlib import contextmanager
import httpx

BASE = 'http://127.0.0.1:18080/api'
CUSTOMER_COOKIE = 'phoenix_customer_18080'
STAFF_COOKIE = 'phoenix_staff_18080'


@contextmanager
def customer():
    client = httpx.Client(base_url=BASE, timeout=30, headers={'Origin': 'http://127.0.0.1:18080'})
    token = client.get('/account/csrf').json()['csrf_token']
    client.headers['X-CSRF-Token'] = token
    email = f'{uuid4()}@example.com'
    password = 'Test-customer-password-123!'
    response = client.post('/account/register', json={'email': email, 'password': password,
                           'is_superuser': True, 'is_verified': True})
    assert response.status_code == 201, response.text
    assert not response.json()['is_superuser']
    assert not response.json()['is_verified']
    response = client.post('/account/login', data={'username': email.upper(), 'password': password})
    assert response.status_code == 204, response.text
    assert 'httponly' in response.headers['set-cookie'].lower()
    try:
        yield client
    finally:
        client.close()


def test_customer_profile_csrf_and_revocation():
    with customer() as first, customer() as second:
        identity = first.get('/account/me').json()
        assert 'hashed_password' not in identity
        assert second.get('/account/me').json()['id'] != identity['id']
        profile = {'first_name': 'Anna', 'last_name': 'Customer', 'phone': '+380671234567'}
        assert first.patch('/account/me', json=profile).status_code == 200
        assert second.get('/account/me').json()['first_name'] == ''
        assert first.patch('/account/me', json={**profile, 'is_superuser': True}).status_code == 422
        assert first.patch('/account/me', json=profile, headers={'X-CSRF-Token': ''}).status_code == 403
        assert first.patch('/account/me', json=profile, headers={'Origin': 'https://evil.example'}).status_code == 403
        assert first.get('/admin/orders').status_code == 401
        assert first.post('/categories', json={'name': 'forbidden'}).status_code == 401
        cookie = first.cookies[CUSTOMER_COOKIE]
        assert first.post('/account/logout').status_code == 204
        assert first.get('/account/me').status_code == 401
        assert httpx.get(BASE + '/account/me', cookies={CUSTOMER_COOKIE: cookie}).status_code == 401


def test_auth_configuration_and_input_rejection():
    with httpx.Client(base_url=BASE) as client:
        assert client.get('/account/me').status_code == 401
        assert client.post('/account/register', json={'email': 'a@example.com', 'password': 'password12345'}).status_code == 403
        client.headers['X-CSRF-Token'] = client.get('/account/csrf').json()['csrf_token']
        assert client.post('/account/register', json={'email': 'x@example.com', 'password': 'short'}).status_code == 422
        assert client.post('/account/login', data={'username': 'nobody@example.com', 'password': 'wrong'}).status_code == 400
        capabilities = client.get('/account/capabilities').json()
        assert capabilities == {'google': False, 'apple': False, 'email_delivery': False}
        assert client.get('/account/oauth/google/start').status_code == 503
        assert client.get('/account/oauth/apple/start').status_code == 503
        assert client.post('/account/forgot-password', json={'email': 'nobody@example.com'}).status_code == 503


def test_browser_origins_and_email_validation():
    with httpx.Client(base_url=BASE, timeout=30) as client:
        client.headers['X-CSRF-Token'] = client.get('/account/csrf').json()['csrf_token']
        for origin in ['http://localhost:18080', 'http://127.0.0.1:18080']:
            response = client.post('/account/register', headers={'Origin': origin},
                                   json={'email': 'invalid-address', 'password': 'Valid-test-password-123'})
            assert response.status_code == 422, response.text
            assert response.json()['detail'][0]['loc'][-1] == 'email'
            assert response.headers['access-control-allow-origin'] == origin
        for origin in ['https://evil.example', 'http://127.0.0.1:8080', 'null']:
            response = client.post('/account/register', headers={'Origin': origin},
                                   json={'email': 'invalid-address', 'password': 'Valid-test-password-123'})
            assert response.status_code == 403
            assert response.json()['detail']['code'] == 'ORIGIN_NOT_ALLOWED'
            assert 'access-control-allow-origin' not in response.headers
