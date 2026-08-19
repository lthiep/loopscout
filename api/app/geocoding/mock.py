from ..schemas import Coordinate, GeocodeResult
from .base import GeocodingProvider


class MockGeocoder(GeocodingProvider):
    name = "mock"
    fixtures = [
        ("Golden Gate Park", "San Francisco, California, United States", 37.7694, -122.4862),
        ("Central Park", "New York, New York, United States", 40.7812, -73.9665),
        ("Hyde Park", "London, United Kingdom", 51.5073, -0.1657),
    ]

    async def search(
        self, query: str, *, limit: int = 5, proximity: Coordinate | None = None
    ) -> list[GeocodeResult]:
        del proximity
        return [
            GeocodeResult(
                id=f"mock:{index}",
                primary=primary,
                secondary=secondary,
                label=f"{primary}, {secondary}",
                coordinate=Coordinate(lat=lat, lon=lon),
                place_type="park",
            )
            for index, (primary, secondary, lat, lon) in enumerate(self.fixtures)
            if query.casefold() in f"{primary}, {secondary}".casefold()
        ][:limit]

    async def reverse(self, coordinate: Coordinate) -> GeocodeResult | None:
        return GeocodeResult(
            id=f"mock:{coordinate.lat:.5f}:{coordinate.lon:.5f}",
            primary="Selected map point",
            secondary=f"{coordinate.lat:.5f}, {coordinate.lon:.5f}",
            label=f"Selected map point, {coordinate.lat:.5f}, {coordinate.lon:.5f}",
            coordinate=coordinate,
            place_type="coordinate",
        )
