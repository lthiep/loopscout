from urllib.parse import quote

from ..schemas import Coordinate, GeocodeResult
from .base import GeocodingProvider
from .http import RetryingJsonClient


class MapTilerGeocoder(GeocodingProvider):
    name = "maptiler"

    def __init__(self, base_url: str, api_key: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.http = RetryingJsonClient()

    async def search(
        self, query: str, *, limit: int = 5, proximity: Coordinate | None = None
    ) -> list[GeocodeResult]:
        params = {"key": self.api_key, "limit": limit, "autocomplete": "true", "language": "en"}
        if proximity:
            params["proximity"] = f"{proximity.lon},{proximity.lat}"
        data = await self.http.get(
            f"{self.base_url}/geocoding/{quote(query, safe='')}.json", params=params
        )
        return self._normalize(data.get("features", []), limit)

    async def reverse(self, coordinate: Coordinate) -> GeocodeResult | None:
        data = await self.http.get(
            f"{self.base_url}/geocoding/{coordinate.lon},{coordinate.lat}.json",
            params={"key": self.api_key, "limit": 1, "language": "en"},
        )
        results = self._normalize(data.get("features", []), 1)
        return results[0] if results else None

    @staticmethod
    def _normalize(features: list[dict], limit: int) -> list[GeocodeResult]:
        results = []
        seen = set()
        for feature in features:
            center = feature.get("center") or feature.get("geometry", {}).get("coordinates")
            if not isinstance(center, list) or len(center) < 2:
                continue
            primary = feature.get("text") or feature.get("place_name") or "Selected location"
            label = feature.get("place_name") or primary
            secondary = label.removeprefix(primary).lstrip(", ")
            key = (label.casefold(), round(center[1] * 10_000), round(center[0] * 10_000))
            if key in seen:
                continue
            seen.add(key)
            results.append(
                GeocodeResult(
                    id=f"maptiler:{feature.get('id', len(results))}",
                    label=label,
                    primary=primary,
                    secondary=secondary,
                    coordinate=Coordinate(lat=center[1], lon=center[0]),
                    place_type=(feature.get("place_type") or ["place"])[0],
                    bbox=feature.get("bbox"),
                )
            )
            if len(results) == limit:
                break
        return results

    async def close(self) -> None:
        await self.http.close()
