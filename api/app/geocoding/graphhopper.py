import hashlib

from ..provider_quota import ProviderCreditQuota
from ..schemas import Coordinate, GeocodeResult
from .base import GeocodingProvider
from .http import RetryingJsonClient


class GraphHopperGeocoder(GeocodingProvider):
    name = "graphhopper"

    def __init__(
        self,
        base_url: str,
        api_key: str,
        *,
        quota: ProviderCreditQuota | None = None,
        credit_cost: float = 0.3,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.http = RetryingJsonClient(quota=quota, credit_cost=credit_cost)

    async def search(
        self, query: str, *, limit: int = 5, proximity: Coordinate | None = None
    ) -> list[GeocodeResult]:
        params: list[tuple[str, str]] = [
            ("key", self.api_key),
            ("q", query),
            ("limit", str(limit * 2)),
            ("locale", "en"),
        ]
        if proximity:
            params.append(("point", f"{proximity.lat},{proximity.lon}"))
        data = await self.http.get(f"{self.base_url}/geocode", params=params)
        return self._normalize(data.get("hits", []), limit)

    async def reverse(self, coordinate: Coordinate) -> GeocodeResult | None:
        data = await self.http.get(
            f"{self.base_url}/geocode",
            params={
                "key": self.api_key,
                "reverse": "true",
                "point": f"{coordinate.lat},{coordinate.lon}",
                "limit": "1",
                "locale": "en",
            },
        )
        results = self._normalize(data.get("hits", []), 1)
        return results[0] if results else None

    @staticmethod
    def _normalize(hits: list[dict], limit: int) -> list[GeocodeResult]:
        results: list[GeocodeResult] = []
        seen: set[tuple[str, int, int]] = set()
        for hit in hits:
            point = hit.get("point") or {}
            if "lat" not in point or "lng" not in point:
                continue
            primary = GraphHopperGeocoder._primary(hit)
            street = hit.get("street")
            house_number = hit.get("housenumber")
            address = f"{house_number} {street}" if house_number and street else street
            context = [address, hit.get("city"), hit.get("state"), hit.get("country")]
            secondary_parts = []
            for value in context:
                if value and value.lower() not in primary.lower() and value not in secondary_parts:
                    secondary_parts.append(value)
            secondary = ", ".join(secondary_parts)
            label = ", ".join(part for part in (primary, secondary) if part)
            key = (label.casefold(), round(point["lat"] * 10_000), round(point["lng"] * 10_000))
            if key in seen:
                continue
            seen.add(key)
            digest = hashlib.sha1(f"{key}".encode(), usedforsecurity=False).hexdigest()[:16]
            extent = hit.get("extent")
            bbox = None
            if isinstance(extent, list) and len(extent) == 4:
                bbox = [float(value) for value in extent]
            results.append(
                GeocodeResult(
                    id=f"graphhopper:{hit.get('osm_id', digest)}:{digest}",
                    label=label or "Selected location",
                    primary=primary or "Selected location",
                    secondary=secondary,
                    coordinate=Coordinate(lat=point["lat"], lon=point["lng"]),
                    place_type=hit.get("osm_value") or "place",
                    bbox=bbox,
                )
            )
            if len(results) == limit:
                break
        return results

    @staticmethod
    def _primary(hit: dict) -> str:
        name = hit.get("name") or hit.get("street") or ""
        house_number = hit.get("housenumber")
        street = hit.get("street")
        if name and street and name.casefold() != street.casefold():
            return name
        if house_number and street:
            return f"{house_number} {street}"
        if house_number and name and not name.startswith(str(house_number)):
            return f"{house_number} {name}"
        return name

    async def close(self) -> None:
        await self.http.close()
