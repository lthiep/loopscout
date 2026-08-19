import math
from uuid import uuid4

from ..schemas import (
    Activity,
    Coordinate,
    DistanceQuality,
    GenerateRouteRequest,
    RouteCandidate,
    RouteInstruction,
    RoutePreferences,
    RouteWarning,
)
from .base import RoutingProvider
from .utils import route_length, sample_waypoints


class MockRoutingProvider(RoutingProvider):
    """Deterministic local provider used when no GraphHopper key is configured."""

    async def generate(self, request: GenerateRouteRequest, seed: int) -> RouteCandidate:
        point_count = 72
        radius_m = request.distance_m / (2 * math.pi)
        lat_scale = radius_m / 111_320
        lon_scale = radius_m / (111_320 * max(0.2, math.cos(math.radians(request.start.lat))))
        phase = (seed % 360) * math.pi / 180
        start_wobble = 1 + 0.12 * math.sin(3 * phase + seed)
        center_lat = request.start.lat - lat_scale * start_wobble * math.sin(phase)
        center_lon = request.start.lon - lon_scale * start_wobble * math.cos(phase)
        coordinates = []
        for index in range(point_count + 1):
            angle = phase + (2 * math.pi * index / point_count)
            wobble = 1 + 0.12 * math.sin(3 * angle + seed)
            coordinates.append(
                Coordinate(
                    lat=center_lat + lat_scale * wobble * math.sin(angle),
                    lon=center_lon + lon_scale * wobble * math.cos(angle),
                )
            )
        coordinates[0] = request.start
        coordinates[-1] = request.start
        distance = int(route_length(coordinates))
        speed = 2.8 if request.activity == Activity.RUNNING else 6.7
        ascent = round((seed % 4 + 1) * distance / 450, 1)
        return RouteCandidate(
            candidate_id=str(uuid4()),
            generation_id="pending",
            activity=request.activity,
            start=request.start,
            start_label=request.start_label,
            requested_distance_m=request.distance_m,
            distance_m=distance,
            duration_s=int(distance / speed),
            ascent_m=ascent,
            descent_m=ascent,
            geometry=coordinates,
            handoff_waypoints=sample_waypoints(coordinates),
            instructions=[
                RouteInstruction(
                    text="Follow the generated loop",
                    distance_m=distance,
                    duration_s=int(distance / speed),
                ),
                RouteInstruction(
                    text="Return to your starting point",
                    from_index=len(coordinates) - 2,
                    to_index=len(coordinates) - 1,
                ),
            ],
            surface_breakdown={"paved": 72.0, "path": 21.0, "unknown": 7.0},
            fit_score=max(70, 94 - seed % 9),
            fit_reasons=["Low-traffic route profile", "Matches your surface preference"],
            warnings=[
                RouteWarning(
                    code="demo_route",
                    message="Demo route: connect GraphHopper for real road and trail routing",
                )
            ],
            distance_quality=DistanceQuality.IDEAL,
            requested_preferences=RoutePreferences(
                surface_preference=request.surface_preference,
                hill_preference=request.hill_preference,
            ),
            applied_preferences=RoutePreferences(
                surface_preference=request.surface_preference,
                hill_preference=request.hill_preference,
            ),
        )
