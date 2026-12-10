import pytest

from app.routing.graphhopper import RoutingProviderError
from app.routing.mock import MockRoutingProvider
from app.routing.service import RouteGenerationService
from app.routing.utils import sample_waypoints
from app.schemas import (
    Activity,
    Coordinate,
    GenerateRouteRequest,
    HillPreference,
    SurfacePreference,
)


def request() -> GenerateRouteRequest:
    return GenerateRouteRequest(
        start=Coordinate(lat=37.7694, lon=-122.4862),
        start_label="Golden Gate Park",
        activity=Activity.RUNNING,
        distance_m=5_000,
        surface_preference=SurfacePreference.MIXED,
        hill_preference=HillPreference.NEUTRAL,
    )


@pytest.mark.asyncio
async def test_mock_provider_generates_three_ranked_loops() -> None:
    result = await RouteGenerationService(MockRoutingProvider()).generate(request())
    assert len(result.candidates) == 3
    assert all(abs(route.distance_m - 5_000) / 5_000 < 0.15 for route in result.candidates)
    assert result.candidates == sorted(
        result.candidates, key=lambda item: item.fit_score, reverse=True
    )


def test_waypoints_sample_quarters_of_route() -> None:
    points = [Coordinate(lat=0, lon=index / 1000) for index in range(9)]
    sampled = sample_waypoints(points)
    assert len(sampled) == 3
    assert [round(point.lon, 3) for point in sampled] == [0.002, 0.004, 0.006]


def test_waypoints_sample_next_vertex_when_target_is_just_past_a_vertex() -> None:
    points = [Coordinate(lat=0, lon=index / 1000) for index in range(8)]
    points.append(Coordinate(lat=0, lon=0.008000004))

    sampled = sample_waypoints(points)

    assert [point.lon for point in sampled] == [0.003, 0.005, 0.007]


def test_activity_distance_bounds() -> None:
    with pytest.raises(ValueError):
        GenerateRouteRequest(
            start=Coordinate(lat=0, lon=0),
            activity=Activity.RUNNING,
            distance_m=999,
            surface_preference=SurfacePreference.PAVED,
            hill_preference=HillPreference.AVOID,
        )


class StrictFailureProvider(MockRoutingProvider):
    def __init__(self) -> None:
        self.requests: list[GenerateRouteRequest] = []

    async def generate(self, route_request: GenerateRouteRequest, seed: int):
        self.requests.append(route_request)
        if route_request.hill_preference == HillPreference.AVOID:
            raise RoutingProviderError(
                "Strict preferences were not routable",
                code="preferences_unroutable",
                retryable=False,
            )
        return await super().generate(route_request, seed)


@pytest.mark.asyncio
async def test_generation_relaxes_secondary_preferences_after_strict_failure() -> None:
    provider = StrictFailureProvider()
    seeds = iter(range(1, 20))
    service = RouteGenerationService(provider, seed_source=lambda: next(seeds))
    strict_request = request().model_copy(
        update={
            "surface_preference": SurfacePreference.TRAIL_FRIENDLY,
            "hill_preference": HillPreference.AVOID,
        }
    )

    result = await service.generate(strict_request)

    assert len(result.candidates) == 3
    assert all(candidate.preferences_relaxed for candidate in result.candidates)
    assert all(
        candidate.applied_preferences.hill_preference == HillPreference.NEUTRAL
        for candidate in result.candidates
    )
    assert provider.requests[:3] == [strict_request] * 3


@pytest.mark.asyncio
async def test_each_generation_receives_a_new_generation_id() -> None:
    seeds = iter(range(20, 100))
    service = RouteGenerationService(MockRoutingProvider(), seed_source=lambda: next(seeds))

    first = await service.generate(request())
    second = await service.generate(request())

    assert first.candidates[0].generation_id != second.candidates[0].generation_id
