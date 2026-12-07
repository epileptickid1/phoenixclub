from test_accounts import customer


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


def test_admin_repair_override_is_audited_and_does_not_forge_approval(admin):
    with customer() as client, customer() as other:
        repair = client.post('/account/repairs', json={'device_name': 'Override test', 'issue_description': 'No power'}).json()
        path = f'/admin/repairs/{repair["id"]}/status-override'
        body = {'status': 'delivered', 'note': 'Device returned by customer request', 'revision': 0}
        assert client.patch(path, json=body).status_code == 401
        assert admin.patch(path, json={**body, 'note': '  '}).status_code == 422
        assert admin.patch(path, json={**body, 'status': 'invented'}).status_code == 422
        result = admin.patch(path, json=body)
        assert result.status_code == 200, result.text
        assert result.json()['quote_approved'] is False
        assert result.json()['estimated_cost'] is None
        assert admin.patch(path, json=body).status_code == 409  # stale concurrent edit
        revision = 1
        for status in ['under_repair', 'rejected', 'under_review', 'accepted', 'cancelled', 'in_transit_to_customer', 'in_transit_to_center']:
            result = admin.patch(path, json={'status': status, 'revision': revision, 'note': 'Correct recorded stage'})
            assert result.status_code == 200, result.text
            assert result.json()['quote_approved'] is False
            revision += 1
        # Ordinary transitions still require actual customer price approval.
        assert admin.patch(f'/admin/repairs/{repair["id"]}', json={'status': 'under_repair', 'revision': revision}).status_code == 409
        details = client.get(f'/account/repairs/{repair["id"]}').json()
        assert len(details['history']) == 9
        assert 'На розгляді → Доставлено' in details['history'][1]['note']
        assert 'Device returned by customer request' in details['history'][1]['note']
        assert len(client.get('/account/chat').json()['messages']) == 8
        assert other.get(f'/account/repairs/{repair["id"]}').status_code == 404
        rows = admin.get('/admin/repairs', params={'status': 'in_transit_to_center'}).json()
        assert all(row['status'] == 'in_transit_to_center' for row in rows)
        assert any(row['id'] == repair['id'] and row['customer_email'] for row in rows)
        # Reopening must not let a new quote inherit approval of the old price.
        base = f'/admin/repairs/{repair["id"]}'
        assert admin.patch(base + '/quote', json={'revision': revision, 'estimated_cost': '100', 'note': 'Initial quote'}).status_code == 200
        revision += 1
        assert client.post(f'/account/repairs/{repair["id"]}/approve', json={'revision': revision}).status_code == 200
        revision += 1
        reopened = admin.patch(path, json={'status': 'under_review', 'note': 'Reassess the device', 'revision': revision})
        assert reopened.status_code == 200
        assert reopened.json()['quote_approved'] is True  # status alone does not change agreement
        revision += 1
        revised = admin.patch(base, json={'status': 'accepted', 'estimated_cost': '200', 'revision': revision})
        assert revised.status_code == 200, revised.text
        assert revised.json()['quote_approved'] is False
        assert admin.patch(base, json={'status': 'in_transit_to_center', 'revision': revision + 1}).status_code == 409
