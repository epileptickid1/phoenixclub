from test_accounts import customer
from test_stack import admin


def test_chat_and_repair_ownership_quotes_history(admin):
    with customer() as first, customer() as second:
        account_id = first.get('/account/me').json()['id']
        assert first.post('/account/chat', json={'body': '<script>plain text</script>'}).status_code == 201
        assert second.get('/account/chat').json()['messages'] == []
        assert second.get(f'/admin/conversations/{account_id}').status_code == 401
        assert admin.post(f'/admin/conversations/{account_id}', json={'body': 'Store reply'}).status_code == 201
        assert first.get('/account/chat').json()['messages'][-1]['sender'] == 'store'
        assert first.post('/account/repairs', json={'device_name': 'Xbox', 'issue_description': 'No video', 'call_me': True}).status_code == 422
        response = first.post('/account/repairs', json={'device_name': 'Xbox', 'issue_description': 'No video'})
        assert response.status_code == 201, response.text
        repair = response.json()
        repair_id = repair['id']
        assert second.get(f'/account/repairs/{repair_id}').status_code == 404
        assert second.post(f'/account/repairs/{repair_id}/approve', json={'revision': 0}).status_code == 404
        assert first.patch(f'/admin/repairs/{repair_id}', json={'status': 'accepted', 'revision': 0, 'estimated_cost': '100'}).status_code == 401
        response = admin.patch(f'/admin/repairs/{repair_id}', json={'status': 'accepted', 'revision': 0, 'estimated_cost': '100'})
        assert response.status_code == 200, response.text
        assert admin.patch(f'/admin/repairs/{repair_id}', json={'status': 'in_transit_to_center', 'revision': 1}).status_code == 409
        assert first.post(f'/account/repairs/{repair_id}/approve', json={'revision': 1}).status_code == 200
        revision = 2
        for status in ['in_transit_to_center', 'under_repair']:
            response = admin.patch(f'/admin/repairs/{repair_id}', json={'status': status, 'revision': revision})
            assert response.status_code == 200, response.text
            revision += 1
        response = admin.patch(f'/admin/repairs/{repair_id}/quote', json={'revision': revision, 'estimated_cost': '150', 'note': 'Extra part required'})
        assert response.status_code == 200, response.text
        assert response.json()['quote_approved'] is False
        revision += 1
        assert admin.patch(f'/admin/repairs/{repair_id}', json={'status': 'in_transit_to_customer', 'revision': revision}).status_code == 409
        assert first.post(f'/account/repairs/{repair_id}/approve', json={'revision': revision - 1}).status_code == 409
        assert first.post(f'/account/repairs/{repair_id}/approve', json={'revision': revision}).status_code == 200
        revision += 1
        for status in ['in_transit_to_customer', 'delivered']:
            response = admin.patch(f'/admin/repairs/{repair_id}', json={'status': status, 'revision': revision})
            assert response.status_code == 200, response.text
            revision += 1
        history = first.get(f'/account/repairs/{repair_id}').json()['history']
        assert len(history) == 9
        assert str(history[1]['quoted_cost']) in ('100', '100.0', '100.00')
        assert str(history[-1]['quoted_cost']) in ('150', '150.0', '150.00')
        assert len(first.get('/account/chat').json()['messages']) == 8
        assert second.get('/account/repairs').json() == []
