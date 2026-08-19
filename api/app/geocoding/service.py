import asyncio
import time
from collections import OrderedDict

from ..schemas import Coordinate, GeocodeResult
from .base import GeocodingError, GeocodingProvider


class GeocodingService:
    def __init__(
        self,
        primary: GeocodingProvider,
        fallback: GeocodingProvider | None = None,
        *,
        ttl_seconds: int = 600,
        max_entries: int = 256,
    ) -> None:
        self.primary = primary
        self.fallback = fallback
        self.ttl_seconds = ttl_seconds
        self.max_entries = max_entries
        self.cache: OrderedDict[str, tuple[float, object]] = OrderedDict()
        self.lock = asyncio.Lock()

    @property
    def provider_name(self) -> str:
        return self.primary.name

    async def search(
        self, query: str, *, limit: int, proximity: Coordinate | None
    ) -> list[GeocodeResult]:
        proximity_key = f"{proximity.lat:.2f},{proximity.lon:.2f}" if proximity else "none"
        key = f"search:{query.casefold().strip()}:{limit}:{proximity_key}"
        cached = await self._get(key)
        if cached is not None:
            return cached  # type: ignore[return-value]
        try:
            results = await self.primary.search(query, limit=limit, proximity=proximity)
        except GeocodingError:
            if not self.fallback:
                raise
            results = await self.fallback.search(query, limit=limit, proximity=proximity)
        await self._put(key, results)
        return results

    async def reverse(self, coordinate: Coordinate) -> GeocodeResult | None:
        key = f"reverse:{coordinate.lat:.5f}:{coordinate.lon:.5f}"
        cached = await self._get(key)
        if cached is not None:
            return cached  # type: ignore[return-value]
        try:
            result = await self.primary.reverse(coordinate)
        except GeocodingError:
            if not self.fallback:
                raise
            result = await self.fallback.reverse(coordinate)
        await self._put(key, result)
        return result

    async def _get(self, key: str) -> object | None:
        async with self.lock:
            cached = self.cache.get(key)
            if not cached:
                return None
            created_at, value = cached
            if created_at + self.ttl_seconds < time.monotonic():
                self.cache.pop(key, None)
                return None
            self.cache.move_to_end(key)
            return value

    async def _put(self, key: str, value: object) -> None:
        async with self.lock:
            self.cache[key] = (time.monotonic(), value)
            self.cache.move_to_end(key)
            while len(self.cache) > self.max_entries:
                self.cache.popitem(last=False)

    async def close(self) -> None:
        await self.primary.close()
        if self.fallback:
            await self.fallback.close()
