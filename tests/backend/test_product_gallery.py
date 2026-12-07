"""Staff gallery edits through the isolated site and its uploads volume."""
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import json
from uuid import uuid4

import httpx
import pytest
from PIL import Image

from test_accounts import STAFF_COOKIE, customer
from test_customer_orders import body as order_body

ORIGIN = 'http://127.0.0.1:18080'


def photo(name='test.png', format='PNG', size=(12, 12), mode='RGB'):
    buffer = BytesIO()
    Image.new(mode, size).save(buffer, format=format)
    return 'images', (name, buffer.getvalue(), 'image/png')


def edit(client, endpoint, expected, keep_ids=(), *, main_id=None, main_upload=None, files=()):
    return client.put(endpoint, data={'edit': json.dumps({
        'expected': [{key: image[key] for key in ('id', 'is_main')} for image in expected],
        'keep_ids': keep_ids,
        'main_image_id': main_id,
        'main_upload_index': main_upload,
    })}, files=files)


def create_product(admin, files=()):
    category = admin.get('/categories').json()[0]['id']
    response = admin.post('/admin/products', files=files, data={
        'name': 'Gallery fixture ' + uuid4().hex, 'category_id': category, 'price': '35.00', 'stock': 2,
    })
    assert response.is_success, response.text
    return response.json()['product_id']


@pytest.fixture
def item(admin):
    ident = create_product(admin)
    try:
        yield ident
    finally:
        assert admin.delete(f'/admin/products/{ident}').is_success


def test_gallery_validates_and_preserves_existing_files(admin, item):
    endpoint = f'/admin/products/{item}/images'
    token = admin.headers['Authorization'].removeprefix('Bearer ')
    with httpx.Client(base_url=ORIGIN + '/api', timeout=30) as unauthorized:
        assert edit(unauthorized, endpoint, []).status_code == 401
        unauthorized.cookies.set(STAFF_COOKIE, token)
        assert edit(unauthorized, endpoint, []).status_code == 403

    saved = edit(admin, endpoint, [], main_upload=1, files=[photo(), photo('download.png', 'WEBP')])
    assert saved.is_success, saved.text
    images = saved.json()['images']
    assert [image['is_main'] for image in images] == [False, True]
    assert images[1]['image_url'].endswith('.webp')
    assert saved.json()['main_image_url'] == images[1]['image_url']
    files_before = [httpx.get(ORIGIN + image['image_url']).content for image in images]

    keep = [image['id'] for image in images]
    assert edit(admin, endpoint, images, [keep[0], keep[0]], main_id=keep[0]).status_code == 422
    assert edit(admin, endpoint, images, [2147483647], main_id=2147483647).status_code == 422
    assert edit(admin, endpoint, images, keep, main_id=keep[0], files=[photo()] * 4).status_code == 422
    assert edit(admin, endpoint, images, [keep[0]], main_upload=1, files=[photo()]).status_code == 422
    assert edit(admin, endpoint, images, [keep[0]], main_upload=0,
                files=[('images', ('fake.png', b'not an image', 'image/png'))]).status_code == 422
    assert edit(admin, endpoint, images, [keep[0]], main_upload=0,
                files=[photo(size=(5001, 5000), mode='1')]).status_code == 422
    assert edit(admin, endpoint, images, [keep[0]], main_upload=0, files=[
        ('images', ('large.png', b'x' * (5 * 1024 * 1024 + 1), 'image/png')),
    ]).status_code == 413
    assert admin.get(f'/products/{item}').json()['images'] == images
    assert [httpx.get(ORIGIN + image['image_url']).content for image in images] == files_before


def test_concurrent_gallery_edit_rejects_stale_retry_and_removes_only_unused_uploads(admin, item):
    endpoint = f'/admin/products/{item}/images'
    first_upload = edit(admin, endpoint, [], main_upload=0, files=[photo()])
    assert first_upload.is_success, first_upload.text
    initial = first_upload.json()['images']
    old_url = initial[0]['image_url']
    assert admin.put(f'/admin/products/{item}', json={'description': 'Edited independently'}).is_success

    with ThreadPoolExecutor(2) as pool:
        responses = list(pool.map(lambda _: edit(admin, endpoint, initial, [initial[0]['id']], main_upload=0,
                                                 files=[photo()]), range(2)))
    assert sorted(response.status_code for response in responses) == [200, 409]
    successful = next(response.json() for response in responses if response.is_success)
    images = successful['images']
    main_url = successful['main_image_url']
    assert len(images) == 2 and main_url != old_url
    assert edit(admin, endpoint, initial, [initial[0]['id']], main_upload=0, files=[photo()]).status_code == 409
    product = admin.get(f'/products/{item}').json()
    assert product['images'] == images and product['description'] == 'Edited independently' and product['stock'] == 2
    assert httpx.get(ORIGIN + old_url).status_code == 200
    assert httpx.get(ORIGIN + main_url).status_code == 200

    remaining = edit(admin, endpoint, images, [initial[0]['id']], main_id=initial[0]['id'])
    assert remaining.is_success and remaining.json()['main_image_url'] == old_url
    assert httpx.get(ORIGIN + main_url).status_code == 404
    assert httpx.get(ORIGIN + old_url).status_code == 200

    removed = edit(admin, endpoint, remaining.json()['images'])
    assert removed.is_success and removed.json() == {'images': [], 'main_image_url': None}
    assert admin.get(f'/products/{item}').json()['main_image_url'] is None
    assert httpx.get(ORIGIN + old_url).status_code == 404


def test_gallery_edit_preserves_existing_order(admin):
    item = create_product(admin, files=[photo()])
    with customer() as account:
        order = account.post('/orders', json=order_body(account, item), headers={'Idempotency-Key': str(uuid4())})
        assert order.is_success, order.text
        details = f"/account/orders/{order.json()['order_id']}"
        snapshot = account.get(details).json()
        before = admin.get(f'/products/{item}').json()
        assert edit(admin, f'/admin/products/{item}/images', before['images']).is_success
        assert account.get(details).json() == snapshot
        assert admin.get(f'/products/{item}').json()['stock'] == before['stock']
