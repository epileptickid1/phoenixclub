"""Two public, keyless feeds. Run independently of the shop."""
import asyncio
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from time import monotonic
from urllib.parse import unquote

import httpx
from fastapi import FastAPI
from fastapi.responses import FileResponse

app = FastAPI(title="Ігрові пропозиції · Phoenix Lab")
DEALS = 'https://www.cheapshark.com/api/1.0/deals'
EXCHANGE = 'https://bank.gov.ua/NBUStatService/v1/statdirectory/exchange'


class Feed:
    def __init__(self, url, params, parse, ttl):
        self.url, self.params, self.parse, self.ttl = url, params, parse, ttl
        self.lock = asyncio.Lock()
        self.data = self.fetched = None
        self.expires = self.retry = 0

    async def get(self, client):
        async with self.lock:
            now = monotonic()
            if now >= self.expires and now >= self.retry:
                try:
                    response = await client.get(self.url, params=self.params)
                    response.raise_for_status()
                    value = self.parse(response.json())
                except (httpx.HTTPError, ValueError, TypeError, KeyError, IndexError, InvalidOperation):
                    self.retry = now + 30
                else:
                    self.data, self.fetched = value, datetime.now(timezone.utc).isoformat()
                    self.expires = now + self.ttl
            stale = now >= self.expires
            available = self.data is not None and now < self.expires + 86400
            return self.data if available else None, {
                'state': ('stale' if stale else 'ok') if available else 'unavailable',
                'fetched_at': self.fetched if available else None,
            }


def deals(rows):
    if not isinstance(rows, list):
        raise ValueError('Expected an array')
    parsed = []
    for row in rows:
        price = Decimal(str(row['salePrice']))
        if not price.is_finite() or price < 0:
            raise ValueError('Invalid offer price')
        parsed.append({'title': str(row['title']), 'usd': price, 'deal': unquote(row['dealID'])})
    return parsed


def exchange(rows):
    row = rows[0]
    rate = Decimal(str(row['rate']))
    if row['cc'] != 'USD' or not rate.is_finite() or rate <= 0:
        raise ValueError('Invalid exchange rate')
    return {'rate': rate, 'date': str(row['exchangedate'])}


offers = Feed(DEALS, {'pageSize': 60, 'sortBy': 'Recent'}, deals, 900)
dollar = Feed(EXCHANGE, {'valcode': 'USD', 'json': ''}, exchange, 3600)


@app.get('/')
async def page():
    return FileResponse(Path(__file__).with_name('index.html'))


@app.get('/api/offers')
async def listing():
    async with httpx.AsyncClient(timeout=8, headers={'User-Agent': 'PhoenixClub-educational-demo/1.0'}) as client:
        (rows, prices_source), (currency, currency_source) = await asyncio.gather(offers.get(client), dollar.get(client))
    items = []
    for row in rows or []:
        uah = (row['usd'] * currency['rate']).quantize(Decimal('.01'), rounding=ROUND_HALF_UP) if currency else None
        items.append({**row, 'usd': str(row['usd']), 'uah': str(uah) if uah is not None else None})
    return {'items': items, 'exchange': currency, 'sources': {'cheapshark': prices_source, 'nbu': currency_source}}
