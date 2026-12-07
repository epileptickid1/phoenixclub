"""Small process-local cache for the two public ID/name lists."""
from time import monotonic

from fastapi import Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Category, Platform


class DirectoryCache:
    def __init__(self, ttl=60):
        self.ttl = ttl
        self.entries = {}
        self.generation = {Category: 0, Platform: 0}

    def invalidate(self, model):
        self.generation[model] += 1
        self.entries.pop(model, None)

    async def read(self, model, db: AsyncSession, response: Response):
        response.headers['Cache-Control'] = 'no-cache'
        cached = self.entries.get(model)
        if cached and cached[0] > monotonic():
            response.headers['X-Directory-Cache'] = 'HIT'
            return cached[1]
        generation = self.generation[model]
        order = (Category.id,) if model is Category else (Platform.name, Platform.id)
        rows = await db.execute(select(model.id, model.name).order_by(*order))
        values = [dict(row) for row in rows.mappings()]
        # A concurrent commit may have invalidated the snapshot during the read.
        if generation == self.generation[model]:
            self.entries[model] = (monotonic() + self.ttl, values)
        response.headers['X-Directory-Cache'] = 'MISS'
        return values


directories = DirectoryCache()
