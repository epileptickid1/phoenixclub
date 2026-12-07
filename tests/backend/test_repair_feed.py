import json

import httpx
import pytest
from websockets.exceptions import InvalidStatus
from websockets.sync.client import connect
from test_accounts import BASE, CUSTOMER_COOKIE, customer

FEED = 'ws://127.0.0.1:18080/api/account/repair-feed'
ORIGIN = 'http://127.0.0.1:18080'


def subscribe(cookies, origin=ORIGIN):
    return connect(FEED, origin=origin, additional_headers={'Cookie': cookies},
                   subprotocols=['graphql-transport-ws'], open_timeout=5)


def test_socket_admission_and_ownership():
    with customer() as owner, customer() as other:
        row = owner.post('/account/repairs', json={'device_name': 'Socket test', 'issue_description': 'No power'})
        repair_id = row.raise_for_status().json()['id']
        cookies = f'{CUSTOMER_COOKIE}={other.cookies[CUSTOMER_COOKIE]}'
        with pytest.raises(InvalidStatus):
            subscribe(cookies, 'https://invalid.example')
        with subscribe(cookies) as socket:
            socket.send(json.dumps({'type': 'connection_init'}))
            assert json.loads(socket.recv(timeout=5))['type'] == 'connection_ack'
            socket.send(json.dumps({'type': 'subscribe', 'id': 'own', 'payload': {
                'query': 'subscription Watch($id:Int!){repairUpdates(repairId:$id){id revision}}',
                'variables': {'id': repair_id}}}))
            result = json.loads(socket.recv(timeout=5))
            if result['type'] == 'error':
                assert result['payload'] and result['payload'][0]['message']
            else:
                assert result['type'] == 'next'
                assert result['payload'].get('data') is None and result['payload']['errors']
        other.post('/account/logout').raise_for_status()
        with pytest.raises(InvalidStatus):
            subscribe(cookies)


def test_repair_feed_checks_owner_and_revoked_sessions():
    with customer() as owner, customer() as other:
        repair = owner.post('/account/repairs', json={'device_name': 'Feed test', 'issue_description': 'No video'})
        repair_id = repair.raise_for_status().json()['id']
        path = f'/account/repairs/{repair_id}/updates'
        assert httpx.get(BASE + path).status_code == 401
        assert other.get(path).status_code == 404
        state = owner.get(path).raise_for_status().json()
        assert state == {'id': repair_id, 'revision': 0, 'status': 'under_review'}
        assert owner.get(path, params={'after': 0, 'wait': 1}).status_code == 204
        query = {'query': 'query($id:Int!){repairStatus(repairId:$id){id revision status}}', 'variables': {'id': repair_id}}
        graph = '/account/repair-feed'
        assert owner.post(graph, json=query).json()['data']['repairStatus'] == state
        denied = other.post(graph, json=query).json()
        assert denied.get('data') is None and denied['errors']
        cookie = owner.cookies[CUSTOMER_COOKIE]
        owner.post('/account/logout').raise_for_status()
        assert httpx.get(BASE + path, cookies={CUSTOMER_COOKIE: cookie}).status_code == 404
