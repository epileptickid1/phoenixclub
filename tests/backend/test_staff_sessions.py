from pathlib import Path

import httpx
from dotenv import dotenv_values
from test_accounts import BASE, STAFF_COOKIE, customer


def test_browser_staff_logout_revokes_server_session_and_preserves_customer(admin):
    env = dotenv_values(Path(__file__).resolve().parents[2] / '.envs/test.env')
    credentials = {'username': env['ADMIN_USERNAME'], 'password': env['TEST_ADMIN_PASSWORD']}
    with customer() as browser:
        response = browser.post('/auth/login?browser=true', json=credentials)
        assert response.status_code == 204 and not response.content
        cookie = response.headers['set-cookie'].lower()
        assert 'httponly' in cookie and 'samesite=strict' in cookie and 'path=/api' in cookie
        assert browser.get('/admin/session').status_code == 200
        assert browser.post('/auth/logout', headers={'X-CSRF-Token': ''}).status_code == 403
        assert browser.post('/auth/logout', headers={'Origin': 'https://invalid.example'}).status_code == 403
        saved = browser.cookies[STAFF_COOKIE]
        assert browser.post('/auth/logout').status_code == 204
        assert browser.post('/auth/logout').status_code == 204
        assert browser.get('/admin/session').status_code == 401
        assert browser.get('/account/me').status_code == 200
        assert httpx.get(BASE + '/admin/session', cookies={STAFF_COOKIE: saved}).status_code == 401
        assert httpx.get(BASE + '/admin/session', headers={'Authorization': 'Bearer ' + saved}).status_code == 401
        assert admin.get('/admin/session').status_code == 200
