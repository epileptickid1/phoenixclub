from uuid import uuid4

import httpx
from test_accounts import BASE


def test_public_directory_cache_refreshes_after_each_staff_commit(admin):
    for resource in ('categories', 'platforms'):
        url = '/' + resource
        name = 'Console ' + uuid4().hex
        created = admin.post(url, json={'name': name})
        created.raise_for_status()
        item = created.json()
        try:
            with httpx.Client(base_url=BASE) as guest:
                assert item in guest.get(url).json()
                cached = guest.get(url)
                assert cached.headers['X-Directory-Cache'] == 'HIT'
                assert item in cached.json()
                if resource == 'platforms':
                    assert guest.get(url + '/suggestions', params={'q': 'ab'}).status_code == 422
                    assert item in guest.get(url + '/suggestions', params={'q': name[-12:]}).json()
                renamed = admin.put(f"{url}/{item['id']}", json={'name': name + ' V2'})
                renamed.raise_for_status()
                result = guest.get(url).json()
                assert renamed.json() in result and item not in result
        finally:
            assert admin.delete(f"{url}/{item['id']}").status_code == 204
        assert all(row['id'] != item['id'] for row in admin.get(url).json())
