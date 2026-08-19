import asyncio

import httpx

from ..provider_quota import ProviderCreditQuota, ProviderQuotaExceeded, parse_retry_after
from .base import GeocodingError


class RetryingJsonClient:
    def __init__(
        self, *, quota: ProviderCreditQuota | None = None, credit_cost: float = 0
    ) -> None:
        self.quota = quota
        self.credit_cost = credit_cost
        self.client = httpx.AsyncClient(timeout=httpx.Timeout(12, connect=4))

    async def get(self, url: str, *, params: dict | list[tuple[str, str]]) -> dict:
        for attempt, delay in enumerate((0.0, 0.25, 0.75)):
            if delay:
                await asyncio.sleep(delay)
            try:
                response = await self._get(url, params)
                if response.status_code == 429:
                    retry_after = parse_retry_after(response.headers.get("Retry-After"))
                    raise GeocodingError(
                        "GraphHopper's request limit was reached.",
                        code="provider_rate_limited",
                        retry_after_seconds=retry_after,
                    )
                if response.status_code >= 500 and attempt < 2:
                    continue
                response.raise_for_status()
                return response.json()
            except ProviderQuotaExceeded as exc:
                raise GeocodingError(
                    str(exc),
                    code="provider_rate_limited",
                    retry_after_seconds=exc.retry_after_seconds,
                ) from exc
            except (httpx.TransportError, ValueError) as exc:
                if attempt == 2:
                    raise GeocodingError("Location search is temporarily unavailable") from exc
            except httpx.HTTPStatusError as exc:
                retryable = exc.response.status_code == 429 or exc.response.status_code >= 500
                raise GeocodingError(
                    "Location search is temporarily unavailable"
                    if retryable
                    else "Location search failed",
                    retryable=retryable,
                ) from exc
        raise GeocodingError("Location search is temporarily unavailable")

    async def _get(self, url: str, params: dict | list[tuple[str, str]]) -> httpx.Response:
        if not self.quota:
            return await self.client.get(url, params=params)
        async with self.quota.request(self.credit_cost):
            response = await self.client.get(url, params=params)
            if response.status_code == 429:
                await self.quota.mark_rate_limited(
                    parse_retry_after(response.headers.get("Retry-After"))
                )
            return response

    async def close(self) -> None:
        await self.client.aclose()
