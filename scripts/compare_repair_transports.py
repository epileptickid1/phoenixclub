"""Compare three clients receiving the same repair revisions on the isolated stack."""
import asyncio
import json
from dataclasses import dataclass, field
from pathlib import Path
from statistics import median
from time import perf_counter
from uuid import uuid4

import httpx
from dotenv import dotenv_values
from websockets.asyncio.client import connect

ORIGIN = 'http://127.0.0.1:18080'
GRAPHQL = 'ws://127.0.0.1:18080/api/account/repair-feed'
CUSTOMER_COOKIE = 'phoenix_customer_18080'
SUBSCRIBE = 'subscription Watch($id:Int!){repairUpdates(repairId:$id){id revision status}}'
STAGES = ('accepted', 'under_repair', 'delivered')


@dataclass
class Observation:
    requests: int = 0
    received_bytes: int = 0
    times: dict = field(default_factory=dict)
    ready: asyncio.Event = field(default_factory=asyncio.Event)

    def observe(self, state):
        self.times.setdefault(state['revision'], perf_counter())
        self.ready.set()


async def poll(client, path, result, long):
    after, delay = -1, .5
    while after < len(STAGES):
        result.requests += 1
        response = await client.get(path, params={'after': after, 'wait': 18 if long else 0})
        response.raise_for_status()
        result.received_bytes += len(response.content)
        if response.status_code == 200:
            state = response.json()
            after, delay = state['revision'], .5
            result.observe(state)
        else:
            delay = min(4, delay * 2)
        if not long and after < len(STAGES):
            await asyncio.sleep(delay)


async def subscribe(cookie, repair_id, result):
    async with connect(GRAPHQL, origin=ORIGIN, additional_headers={'Cookie': f'{CUSTOMER_COOKIE}={cookie}'},
                       subprotocols=['graphql-transport-ws'], open_timeout=10) as ws:
        result.requests = 1  # HTTP upgrade; protocol messages are separate.
        await ws.send(json.dumps({'type': 'connection_init'}))
        ack = await ws.recv()
        assert json.loads(ack)['type'] == 'connection_ack', ack
        result.received_bytes += len(ack.encode())
        await ws.send(json.dumps({'id': 'repair', 'type': 'subscribe', 'payload': {
            'query': SUBSCRIBE, 'variables': {'id': repair_id}}}))
        async for frame in ws:
            result.received_bytes += len(frame.encode())
            msg = json.loads(frame)
            if msg['type'] == 'ping':
                await ws.send(json.dumps({'type': 'pong'}))
                continue
            state = msg['payload']['data']['repairUpdates']
            result.observe(state)
            if state['revision'] == len(STAGES):
                return


async def run():
    config = dotenv_values(Path(__file__).resolve().parents[1] / '.envs/test.env')
    async with (httpx.AsyncClient(base_url=ORIGIN + '/api', headers={'Origin': ORIGIN}, timeout=25) as customer,
                httpx.AsyncClient(base_url=ORIGIN + '/api', timeout=25) as staff):
        email, password = f'transports-{uuid4().hex}@example.com', uuid4().hex + 'A1!'
        customer.headers['X-CSRF-Token'] = (await customer.get('/account/csrf')).raise_for_status().json()['csrf_token']
        (await customer.post('/account/register', json={'email': email, 'password': password})).raise_for_status()
        (await customer.post('/account/login', data={'username': email, 'password': password})).raise_for_status()
        token = (await staff.post('/auth/login', json={'username': config['ADMIN_USERNAME'],
                     'password': config['TEST_ADMIN_PASSWORD']})).raise_for_status().json()['access_token']
        staff.headers['Authorization'] = 'Bearer ' + token
        fixture = await customer.post('/account/repairs', json={'device_name': 'Transport benchmark',
                                    'issue_description': 'Isolated synthetic fixture'})
        repair_id = fixture.raise_for_status().json()['id']
        path = f'/account/repairs/{repair_id}/updates'
        websocket, long, adaptive = Observation(), Observation(), Observation()
        starts = {}
        async with asyncio.timeout(65), asyncio.TaskGroup() as workers:
            workers.create_task(subscribe(customer.cookies[CUSTOMER_COOKIE], repair_id, websocket))
            workers.create_task(poll(customer, path, long, True))
            workers.create_task(poll(customer, path, adaptive, False))
            await asyncio.gather(*(s.ready.wait() for s in (websocket, long, adaptive)))
            for revision, stage in enumerate(STAGES, start=1):
                await asyncio.sleep(2)
                starts[revision] = perf_counter()
                change = await staff.patch(f'/admin/repairs/{repair_id}/status-override',
                    json={'status': stage, 'revision': revision - 1, 'note': 'Synthetic transport comparison'})
                change.raise_for_status()
                # All three observe the same event before the next change.
                while any(revision not in s.times for s in (websocket, long, adaptive)):
                    await asyncio.sleep(.02)
        for name, result in [('WebSocket/GraphQL', websocket), ('long poll', long), ('adaptive poll', adaptive)]:
            latency = [round((result.times[n] - start) * 1000, 1) for n, start in starts.items()]
            print(f'{name}: HTTP requests={result.requests}, received payload bytes={result.received_bytes}, '
                  f'latencies ms={latency}, median ms={median(latency)}')


if __name__ == '__main__':
    asyncio.run(run())
