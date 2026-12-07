import unittest
from decimal import Decimal

import httpx
from app import Feed, deals, exchange


class FeedsTest(unittest.IsolatedAsyncioTestCase):
    async def test_cache_and_outage(self):
        requests = []
        def respond(request):
            requests.append(request)
            if len(requests) > 1:
                return httpx.Response(503)
            return httpx.Response(200, json=[{'cc': 'USD', 'rate': 40.125, 'exchangedate': '01.05.2026'}])
        source = Feed('https://example.org/', {}, exchange, 60)
        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
            value, state = await source.get(client)
            self.assertEqual(value['rate'], Decimal('40.125'))
            self.assertEqual(state['state'], 'ok')
            await source.get(client)
            self.assertEqual(len(requests), 1)
            from time import monotonic
            source.expires = monotonic() - 1
            self.assertEqual((await source.get(client))[1]['state'], 'stale')
            source.expires -= 86400
            self.assertEqual(await source.get(client), (None, {'state': 'unavailable', 'fetched_at': None}))
            self.assertEqual(len(requests), 2)

    def test_preescaped_deal_id_is_decoded_once(self):
        row = deals([{'title': 'Game', 'dealID': 'a%2Fb%2Bc%3D', 'salePrice': '2.34'}])[0]
        self.assertEqual((row['deal'], row['usd']), ('a/b+c=', Decimal('2.34')))

    def test_nonfinite_or_negative_offer_invalidates_the_feed(self):
        for price in ('Infinity', 'NaN', '-1.00'):
            with self.subTest(price=price), self.assertRaises(ValueError):
                deals([{'title': 'Game', 'dealID': 'id', 'salePrice': price}])
