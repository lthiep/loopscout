import asyncio
import logging
import secrets
from collections.abc import Callable
from statistics import median
from uuid import uuid4

from ..schemas import (
    Activity,
    DistanceQuality,
    GenerateRouteRequest,
    GenerateRouteResponse,
    HillPreference,
    RouteCandidate,
    RoutePreferences,
    RouteWarning,
    SurfacePreference,
)
from .base import RoutingProvider
from .graphhopper import RoutingProviderError
from .utils import overlap_ratio

logger = logging.getLogger(__name__)

SeedSource = Callable[[], int]


class RouteGenerationService:
    def __init__(self, provider: RoutingProvider, seed_source: SeedSource | None = None) -> None:
        self.provider = provider
        self.seed_source = seed_source or (lambda: secrets.randbelow(2_000_000_000))

    async def generate(self, request: GenerateRouteRequest) -> GenerateRouteResponse:
        generation_id = str(uuid4())
        candidates: list[RouteCandidate] = []
        failures: list[RoutingProviderError] = []

        strict_results = await self._batch(request, count=3)
        self._collect(strict_results, candidates, failures)

        # A second batch is only charged when the first did not produce three distinct options.
        provider_blocked = (
            not candidates
            and failures
            and all(
                failure.code in {"provider_rate_limited", "provider_unavailable"}
                for failure in failures
            )
        )
        if len(candidates) < 3 and not provider_blocked:
            relaxed_request = self._relaxed_request(request)
            retry_request = self._calibrated_request(relaxed_request, candidates)
            relaxed_results = await self._batch(retry_request, count=3)
            before = len(candidates)
            self._collect(relaxed_results, candidates, failures)
            if len(candidates) > before:
                for candidate in candidates[before:]:
                    self._mark_relaxed(candidate, request, relaxed_request)

        if not candidates:
            error = (
                failures[-1]
                if failures
                else RoutingProviderError(
                    "No pedestrian or cycling network was found near this start point.",
                    code="no_routable_network",
                    retryable=False,
                )
            )
            logger.warning(
                "route_generation_failed generation_id=%s code=%s", generation_id, error.code
            )
            raise error

        for candidate in candidates:
            candidate.generation_id = generation_id
            candidate.requested_distance_m = request.distance_m
            candidate.requested_preferences = RoutePreferences(
                surface_preference=request.surface_preference,
                hill_preference=request.hill_preference,
            )
            self._rank(candidate, request)

        if failures:
            logger.info(
                "route_generation_partial generation_id=%s provider_failures=%d candidates=%d",
                generation_id,
                len(failures),
                len(candidates),
            )

        candidates.sort(key=lambda candidate: candidate.fit_score, reverse=True)
        message = self._summary(candidates[:3])
        return GenerateRouteResponse(candidates=candidates[:3], message=message)

    async def _batch(
        self, request: GenerateRouteRequest, *, count: int
    ) -> list[RouteCandidate | BaseException]:
        seeds = {self.seed_source() for _ in range(count * 2)}
        selected_seeds = list(seeds)[:count]
        while len(selected_seeds) < count:
            selected_seeds.append(self.seed_source())
        return await asyncio.gather(
            *(self.provider.generate(request, seed) for seed in selected_seeds),
            return_exceptions=True,
        )

    @staticmethod
    def _collect(
        results: list[RouteCandidate | BaseException],
        candidates: list[RouteCandidate],
        failures: list[RoutingProviderError],
    ) -> None:
        for result in results:
            if isinstance(result, BaseException):
                if isinstance(result, RoutingProviderError):
                    failures.append(result)
                continue
            if any(overlap_ratio(result.geometry, other.geometry) >= 0.78 for other in candidates):
                continue
            candidates.append(result)

    @staticmethod
    def _relaxed_request(request: GenerateRouteRequest) -> GenerateRouteRequest:
        # Road-bike surfaces remain strict; relaxing them could produce an unsafe route.
        surface = request.surface_preference
        if request.activity == Activity.RUNNING and surface != SurfacePreference.MIXED:
            surface = SurfacePreference.MIXED
        return request.model_copy(
            update={
                "surface_preference": surface,
                "hill_preference": HillPreference.NEUTRAL,
            }
        )

    @staticmethod
    def _calibrated_request(
        request: GenerateRouteRequest, candidates: list[RouteCandidate]
    ) -> GenerateRouteRequest:
        if not candidates:
            return request
        typical_distance = median(candidate.distance_m for candidate in candidates)
        if typical_distance <= 0:
            return request
        ratio = request.distance_m / typical_distance
        if 0.85 <= ratio <= 1.15:
            return request
        adjusted = round(request.distance_m * max(0.65, min(1.35, ratio)))
        return request.model_copy(update={"distance_m": adjusted})

    @staticmethod
    def _mark_relaxed(
        candidate: RouteCandidate,
        requested: GenerateRouteRequest,
        applied: GenerateRouteRequest,
    ) -> None:
        candidate.applied_preferences = RoutePreferences(
            surface_preference=applied.surface_preference,
            hill_preference=applied.hill_preference,
        )
        candidate.preferences_relaxed = (
            requested.surface_preference != applied.surface_preference
            or requested.hill_preference != applied.hill_preference
        )
        if candidate.preferences_relaxed:
            candidate.warnings.append(
                RouteWarning(
                    code="preferences_relaxed",
                    message="Some preferences were relaxed to find a usable loop",
                )
            )

    @staticmethod
    def _rank(candidate: RouteCandidate, request: GenerateRouteRequest) -> None:
        delta = abs(candidate.distance_m - request.distance_m) / request.distance_m
        if delta <= 0.15:
            candidate.distance_quality = DistanceQuality.IDEAL
        elif delta <= 0.35:
            candidate.distance_quality = DistanceQuality.ACCEPTABLE
            candidate.warnings.append(
                RouteWarning(
                    code="distance_outside_target",
                    message="This loop is outside the ideal 15% distance range",
                )
            )
        else:
            candidate.distance_quality = DistanceQuality.FALLBACK
            candidate.warnings.append(
                RouteWarning(
                    code="distance_fallback",
                    message="This is the closest usable loop found for the requested distance",
                )
            )

        score = 100 - min(50, round(delta * 100))
        unpaved = sum(
            percent
            for surface, percent in candidate.surface_breakdown.items()
            if surface in {"gravel", "dirt", "sand", "ground", "unpaved"}
        )
        if request.surface_preference == SurfacePreference.PAVED:
            score -= round(unpaved * 0.45)
        elif request.surface_preference == SurfacePreference.TRAIL_FRIENDLY:
            score += min(10, round(unpaved * 0.2))

        ascent_per_km = candidate.ascent_m / max(1, candidate.distance_m / 1000)
        if request.hill_preference == HillPreference.AVOID:
            score -= min(20, round(max(0, ascent_per_km - 10) * 0.7))
        elif request.hill_preference == HillPreference.PREFER:
            score += min(12, round(ascent_per_km / 5))

        if candidate.preferences_relaxed:
            score -= 8
        candidate.fit_score = max(0, min(100, score))

    @staticmethod
    def _summary(candidates: list[RouteCandidate]) -> str | None:
        if len(candidates) < 3:
            plural = "s" if len(candidates) != 1 else ""
            return f"Found {len(candidates)} distinct loop{plural} nearby."
        if any(candidate.preferences_relaxed for candidate in candidates):
            return "Some options use relaxed preferences; each change is marked on the route."
        if any(candidate.distance_quality == DistanceQuality.FALLBACK for candidate in candidates):
            return "Some options are outside the requested distance; actual distances are shown."
        return None
