from uuid import uuid4

import httpx

from ..provider_quota import ProviderCreditQuota, ProviderQuotaExceeded, parse_retry_after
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
from .utils import sample_waypoints, surface_breakdown


class RoutingProviderError(RuntimeError):
    def __init__(
        self,
        message: str,
        *,
        code: str = "routing_unavailable",
        retryable: bool = True,
        retry_after_seconds: int | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.retryable = retryable
        self.retry_after_seconds = retry_after_seconds


class GraphHopperProvider(RoutingProvider):
    def __init__(
        self,
        base_url: str,
        api_key: str,
        *,
        quota: ProviderCreditQuota | None = None,
        credit_cost: float = 2,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.quota = quota
        self.credit_cost = credit_cost
        self.client = httpx.AsyncClient(timeout=httpx.Timeout(18, connect=5))

    async def generate(self, request: GenerateRouteRequest, seed: int) -> RouteCandidate:
        payload = {
            "points": [[request.start.lon, request.start.lat]],
            "profile": "foot" if request.activity == Activity.RUNNING else "bike",
            "algorithm": "round_trip",
            # GraphHopper's POST schema keeps the dotted round-trip parameter names.
            "round_trip.distance": request.distance_m,
            "round_trip.seed": seed,
            "points_encoded": False,
            "elevation": True,
            "instructions": True,
            "details": ["surface", "road_class", "road_environment"],
            "custom_model": self._custom_model(request),
        }
        try:
            response = await self._post(payload)
            if response.status_code == 429:
                retry_after = parse_retry_after(response.headers.get("Retry-After"))
                raise RoutingProviderError(
                    "GraphHopper's request limit was reached. Wait before generating again.",
                    code="provider_rate_limited",
                    retry_after_seconds=retry_after,
                )
            response.raise_for_status()
            data = response.json()
            path = data["paths"][0]
        except ProviderQuotaExceeded as exc:
            raise RoutingProviderError(
                str(exc),
                code="provider_rate_limited",
                retry_after_seconds=exc.retry_after_seconds,
            ) from exc
        except httpx.HTTPStatusError as exc:
            status = exc.response.status_code
            if status >= 500:
                raise RoutingProviderError(
                    "The routing service is temporarily unavailable.",
                    code="provider_unavailable",
                ) from exc
            raise RoutingProviderError(
                "These preferences could not be routed from this start point.",
                code="preferences_unroutable",
                retryable=False,
            ) from exc
        except (httpx.TransportError, KeyError, IndexError, ValueError) as exc:
            raise RoutingProviderError(
                "The routing provider did not return a usable route.",
                code="provider_invalid_response",
            ) from exc

        raw_points = path["points"]["coordinates"]
        points = [Coordinate(lon=item[0], lat=item[1]) for item in raw_points]
        breakdown = surface_breakdown(points, path.get("details", {}).get("surface"))
        fit_score, reasons, warnings = self._score(request, path, breakdown)
        instructions = [
            RouteInstruction(
                text=item.get("text", "Continue"),
                distance_m=round(item.get("distance", 0)),
                duration_s=round(item.get("time", 0) / 1000),
                sign=item.get("sign", 0),
                from_index=item.get("interval", [0, 0])[0],
                to_index=item.get("interval", [0, 0])[1],
            )
            for item in path.get("instructions", [])
        ]
        activity_speed_mps = 2.8 if request.activity == Activity.RUNNING else 6.7
        return RouteCandidate(
            candidate_id=str(uuid4()),
            activity=request.activity,
            start=request.start,
            start_label=request.start_label,
            requested_distance_m=request.distance_m,
            distance_m=round(path["distance"]),
            duration_s=round(path["distance"] / activity_speed_mps),
            ascent_m=path.get("ascend", 0),
            descent_m=path.get("descend", 0),
            geometry=points,
            handoff_waypoints=sample_waypoints(points),
            instructions=instructions,
            surface_breakdown=breakdown,
            fit_score=fit_score,
            fit_reasons=reasons,
            warnings=warnings,
            generation_id="pending",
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

    async def _post(self, payload: dict) -> httpx.Response:
        if not self.quota:
            return await self.client.post(
                f"{self.base_url}/route", params={"key": self.api_key}, json=payload
            )
        async with self.quota.request(self.credit_cost):
            response = await self.client.post(
                f"{self.base_url}/route", params={"key": self.api_key}, json=payload
            )
            if response.status_code == 429:
                await self.quota.mark_rate_limited(
                    parse_retry_after(response.headers.get("Retry-After"))
                )
            return response

    @staticmethod
    def _custom_model(request: GenerateRouteRequest) -> dict:
        priority = [
            {"if": "road_class == MOTORWAY || road_class == TRUNK", "multiply_by": "0.05"},
        ]
        if request.surface_preference.value == "paved":
            priority.append(
                {
                    "if": "surface == GRAVEL || surface == DIRT || surface == SAND",
                    "multiply_by": "0.2",
                }
            )
        elif request.surface_preference.value == "trail_friendly":
            priority.append({"if": "road_environment == ROAD", "multiply_by": "0.65"})
        distance_influence = 110 if request.hill_preference.value == "avoid" else 70
        return {"priority": priority, "distance_influence": distance_influence}

    @staticmethod
    def _score(
        request: GenerateRouteRequest, path: dict, breakdown: dict[str, float]
    ) -> tuple[int, list[str], list[RouteWarning]]:
        delta = abs(path["distance"] - request.distance_m) / request.distance_m
        score = 100 - min(30, round(delta * 100))
        unpaved = sum(
            value for key, value in breakdown.items() if key in {"gravel", "dirt", "sand", "ground"}
        )
        reasons = []
        if delta <= 0.1:
            reasons.append("Close to your target distance")
        if request.surface_preference.value == "paved" and unpaved <= 10:
            reasons.append("Mostly paved")
        elif request.surface_preference.value != "paved" and unpaved >= 10:
            reasons.append("Includes varied surfaces")
        ascent_per_km = path.get("ascend", 0) / max(1, path["distance"] / 1000)
        if request.hill_preference.value == "avoid" and ascent_per_km < 12:
            reasons.append("Relatively gentle elevation")
        elif request.hill_preference.value == "prefer" and ascent_per_km > 18:
            reasons.append("Includes meaningful climbing")
        warnings: list[RouteWarning] = []
        if breakdown.get("unknown", 0) > 20:
            warnings.append(
                RouteWarning(
                    code="surface_data_incomplete",
                    message="Surface data is incomplete for part of this route",
                )
            )
            score -= 5
        return max(0, min(100, score)), reasons[:3], warnings
