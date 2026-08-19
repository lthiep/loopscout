from app.geocoding.base import GeocodingProvider
from app.geocoding.graphhopper import GraphHopperGeocoder
from app.geocoding.maptiler import MapTilerGeocoder
from app.geocoding.service import GeocodingService
from app.schemas import Coordinate, GeocodeResult


class CountingGeocoder(GeocodingProvider):
    name = "counting"

    def __init__(self) -> None:
        self.search_calls = 0
        self.reverse_calls = 0

    async def search(
        self, query: str, *, limit: int = 5, proximity: Coordinate | None = None
    ) -> list[GeocodeResult]:
        del query, limit, proximity
        self.search_calls += 1
        return [
            GeocodeResult(
                id="place:1",
                label="Space Needle, Seattle, Washington",
                primary="Space Needle",
                secondary="Seattle, Washington",
                coordinate=Coordinate(lat=47.6205, lon=-122.3493),
            )
        ]

    async def reverse(self, coordinate: Coordinate) -> GeocodeResult | None:
        self.reverse_calls += 1
        return GeocodeResult(
            id="address:1",
            label="400 Broad Street, Seattle, Washington",
            primary="400 Broad Street",
            secondary="Seattle, Washington",
            coordinate=coordinate,
        )


async def test_geocoding_service_caches_forward_and_reverse_results() -> None:
    provider = CountingGeocoder()
    service = GeocodingService(provider)
    coordinate = Coordinate(lat=47.6205, lon=-122.3493)

    await service.search("Space Needle", limit=5, proximity=coordinate)
    await service.search("Space Needle", limit=5, proximity=coordinate)
    await service.reverse(coordinate)
    await service.reverse(coordinate)

    assert provider.search_calls == 1
    assert provider.reverse_calls == 1


def test_graphhopper_normalization_preserves_landmark_name_and_deduplicates() -> None:
    hit = {
        "osm_id": 1,
        "name": "Space Needle",
        "housenumber": "400",
        "street": "Broad Street",
        "city": "Seattle",
        "state": "Washington",
        "country": "United States",
        "osm_value": "attraction",
        "point": {"lat": 47.6205, "lng": -122.3493},
    }
    results = GraphHopperGeocoder._normalize([hit, hit], 5)

    assert len(results) == 1
    assert results[0].primary == "Space Needle"
    assert results[0].secondary.startswith("400 Broad Street")


def test_maptiler_normalization_uses_place_context() -> None:
    results = MapTilerGeocoder._normalize(
        [
            {
                "id": "poi.1",
                "text": "Space Needle",
                "place_name": "Space Needle, Seattle, Washington, United States",
                "center": [-122.3493, 47.6205],
                "place_type": ["poi"],
            }
        ],
        5,
    )

    assert results[0].primary == "Space Needle"
    assert results[0].secondary == "Seattle, Washington, United States"
