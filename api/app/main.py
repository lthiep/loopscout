import hashlib
import secrets
from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .auth import CurrentUser, require_user
from .config import get_settings
from .database import engine, get_db
from .geocoding.base import GeocodingError
from .geocoding.graphhopper import GraphHopperGeocoder
from .geocoding.maptiler import MapTilerGeocoder
from .geocoding.mock import MockGeocoder
from .geocoding.service import GeocodingService
from .models import Base, SavedRoute
from .provider_quota import ProviderCreditQuota
from .routing.graphhopper import GraphHopperProvider, RoutingProviderError
from .routing.mock import MockRoutingProvider
from .routing.service import RouteGenerationService
from .schemas import (
    Coordinate,
    GenerateRouteRequest,
    GenerateRouteResponse,
    GeocodeResult,
    ProviderQuotaStatus,
    RoutePreferences,
    SavedRouteResponse,
    SaveRouteRequest,
    ShareResponse,
    UpdateRouteRequest,
)
from .services.gpx import build_gpx, safe_gpx_filename

settings = get_settings()
graphhopper_quota = (
    ProviderCreditQuota(
        provider="graphhopper",
        daily_limit=settings.graphhopper_daily_credit_limit,
        daily_reserve=settings.graphhopper_daily_credit_reserve,
        minute_limit=settings.graphhopper_minute_credit_limit,
        max_concurrency=settings.graphhopper_max_concurrency,
        min_request_interval_seconds=settings.graphhopper_min_request_interval_seconds,
        initial_daily_used=settings.graphhopper_credits_used_today,
        initial_daily_used_date=settings.graphhopper_credits_used_date,
    )
    if settings.graphhopper_api_key
    else None
)
provider = (
    MockRoutingProvider()
    if settings.use_mock_routing
    else GraphHopperProvider(
        settings.graphhopper_base_url,
        settings.graphhopper_api_key,
        quota=graphhopper_quota,
        credit_cost=settings.graphhopper_round_trip_credit_cost,
    )
)
generator = RouteGenerationService(provider)
if settings.maptiler_api_key:
    fallback_geocoder = (
        GraphHopperGeocoder(
            settings.graphhopper_base_url,
            settings.graphhopper_api_key,
            quota=graphhopper_quota,
            credit_cost=settings.graphhopper_geocode_credit_cost,
        )
        if settings.graphhopper_api_key
        else None
    )
    geocoder = GeocodingService(
        MapTilerGeocoder(settings.maptiler_base_url, settings.maptiler_api_key),
        fallback_geocoder,
    )
elif settings.graphhopper_api_key:
    geocoder = GeocodingService(
        GraphHopperGeocoder(
            settings.graphhopper_base_url,
            settings.graphhopper_api_key,
            quota=graphhopper_quota,
            credit_cost=settings.graphhopper_geocode_credit_cost,
        )
    )
else:
    geocoder = GeocodingService(MockGeocoder())


async def ensure_local_schema(connection) -> None:
    if connection.dialect.name != "sqlite":
        return
    columns = await connection.exec_driver_sql("PRAGMA table_info(saved_routes)")
    existing = {row[1] for row in columns.fetchall()}
    additions = {
        "generation_id": "VARCHAR(36) NOT NULL DEFAULT 'legacy'",
        "distance_quality": "VARCHAR(16) NOT NULL DEFAULT 'acceptable'",
        "requested_preferences": "JSON NOT NULL DEFAULT '{}'",
        "applied_preferences": "JSON NOT NULL DEFAULT '{}'",
        "preferences_relaxed": "BOOLEAN NOT NULL DEFAULT 0",
    }
    for name, definition in additions.items():
        if name not in existing:
            # This compatibility path only upgrades the local SQLite database.
            await connection.exec_driver_sql(
                f"ALTER TABLE saved_routes ADD COLUMN {name} {definition}"
            )


@asynccontextmanager
async def lifespan(_: FastAPI):
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
        await ensure_local_schema(connection)
    if graphhopper_quota:
        await graphhopper_quota.start()
    yield
    if isinstance(provider, GraphHopperProvider):
        await provider.client.aclose()
    await geocoder.close()


app = FastAPI(title="LoopScout API", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_id_header(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID") or str(uuid4())
    request.state.request_id = request_id
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    return response


def serialize_route(route: SavedRoute) -> SavedRouteResponse:
    requested_preferences = route.requested_preferences or {
        "surface_preference": route.surface_preference,
        "hill_preference": route.hill_preference,
    }
    applied_preferences = route.applied_preferences or requested_preferences
    warnings = [
        item if isinstance(item, dict) else {"code": "legacy_warning", "message": str(item)}
        for item in route.warnings
    ]
    return SavedRouteResponse(
        id=route.id,
        name=route.name,
        activity=route.activity,
        start=Coordinate(lat=route.start_lat, lon=route.start_lon),
        start_label=route.start_label,
        requested_distance_m=route.requested_distance_m,
        distance_m=route.actual_distance_m,
        duration_s=route.duration_s,
        ascent_m=route.ascent_m,
        descent_m=route.descent_m,
        surface_preference=route.surface_preference,
        hill_preference=route.hill_preference,
        geometry=route.geometry,
        handoff_waypoints=route.handoff_waypoints,
        instructions=route.instructions,
        surface_breakdown=route.surface_breakdown,
        fit_score=route.fit_score,
        fit_reasons=route.fit_reasons,
        warnings=warnings,
        generation_id=route.generation_id or "legacy",
        distance_quality=route.distance_quality or "acceptable",
        requested_preferences=RoutePreferences(**requested_preferences),
        applied_preferences=RoutePreferences(**applied_preferences),
        preferences_relaxed=route.preferences_relaxed,
        share_enabled=route.share_enabled,
        # The raw share token is only returned when issued; only its digest is persisted.
        share_url=None,
        created_at=route.created_at,
        updated_at=route.updated_at,
    )


def public_web_url(request: Request) -> str:
    """Resolve share links from configuration or the original proxy request."""
    if settings.public_web_url:
        return settings.public_web_url.rstrip("/")
    forwarded_host = request.headers.get("x-forwarded-host")
    host = forwarded_host or request.headers.get("host", "localhost:5173")
    forwarded_proto = request.headers.get("x-forwarded-proto")
    scheme = forwarded_proto or request.url.scheme
    return f"{scheme}://{host}"


async def owned_route(route_id: str, user: CurrentUser, db: AsyncSession) -> SavedRoute:
    route = await db.scalar(
        select(SavedRoute).where(SavedRoute.id == route_id, SavedRoute.user_id == user.id)
    )
    if route is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Route not found")
    return route


@app.get("/health")
async def health() -> dict[str, str]:
    return {
        "status": "ok",
        "routing": "mock" if settings.use_mock_routing else "graphhopper",
        "geocoding": geocoder.provider_name,
    }


@app.post("/v1/routes/generate", response_model=GenerateRouteResponse)
async def generate_routes(payload: GenerateRouteRequest) -> GenerateRouteResponse:
    try:
        return await generator.generate(payload)
    except RoutingProviderError as exc:
        if exc.code == "provider_rate_limited":
            error_status = status.HTTP_429_TOO_MANY_REQUESTS
        else:
            error_status = (
                status.HTTP_503_SERVICE_UNAVAILABLE
                if exc.retryable
                else status.HTTP_422_UNPROCESSABLE_CONTENT
            )
        headers = (
            {"Retry-After": str(exc.retry_after_seconds)}
            if exc.retry_after_seconds
            else None
        )
        raise HTTPException(
            error_status,
            {
                "code": exc.code,
                "message": str(exc),
                "retry_after_seconds": exc.retry_after_seconds,
            },
            headers=headers,
        ) from exc


@app.get("/v1/provider/quota", response_model=ProviderQuotaStatus)
async def provider_quota_status() -> ProviderQuotaStatus:
    if not graphhopper_quota:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Provider quota is not configured")
    snapshot = await graphhopper_quota.snapshot(
        next_request_cost=settings.graphhopper_round_trip_credit_cost * 3
    )
    return ProviderQuotaStatus(
        provider="graphhopper",
        daily_limit=snapshot.daily_limit,
        daily_reserve=snapshot.daily_reserve,
        estimated_daily_used=snapshot.daily_used,
        estimated_daily_remaining=snapshot.daily_remaining,
        minute_limit=snapshot.minute_limit,
        minute_used=snapshot.minute_used,
        reset_at=snapshot.reset_at,
        retry_after_seconds=snapshot.retry_after_seconds,
    )


@app.get("/v1/locations/search", response_model=list[GeocodeResult])
async def search_locations(
    q: str = Query(min_length=2, max_length=120),
    limit: int = Query(default=5, ge=1, le=8),
    proximity_lat: float | None = Query(default=None, ge=-90, le=90),
    proximity_lon: float | None = Query(default=None, ge=-180, le=180),
) -> list[GeocodeResult]:
    proximity = None
    if proximity_lat is not None and proximity_lon is not None:
        proximity = Coordinate(lat=proximity_lat, lon=proximity_lon)
    try:
        return await geocoder.search(q, limit=limit, proximity=proximity)
    except GeocodingError as exc:
        error_status = (
            status.HTTP_429_TOO_MANY_REQUESTS
            if exc.code == "provider_rate_limited"
            else status.HTTP_503_SERVICE_UNAVAILABLE
        )
        headers = (
            {"Retry-After": str(exc.retry_after_seconds)}
            if exc.retry_after_seconds
            else None
        )
        raise HTTPException(error_status, str(exc), headers=headers) from exc


@app.get("/v1/locations/reverse", response_model=GeocodeResult)
async def reverse_location(
    lat: float = Query(ge=-90, le=90), lon: float = Query(ge=-180, le=180)
) -> GeocodeResult:
    try:
        result = await geocoder.reverse(Coordinate(lat=lat, lon=lon))
    except GeocodingError as exc:
        error_status = (
            status.HTTP_429_TOO_MANY_REQUESTS
            if exc.code == "provider_rate_limited"
            else status.HTTP_503_SERVICE_UNAVAILABLE
        )
        headers = (
            {"Retry-After": str(exc.retry_after_seconds)}
            if exc.retry_after_seconds
            else None
        )
        raise HTTPException(error_status, str(exc), headers=headers) from exc
    if result is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No address was found for this point")
    return result


@app.get("/v1/geocode", response_model=list[GeocodeResult], deprecated=True)
async def legacy_geocode(q: str = Query(min_length=2, max_length=120)) -> list[GeocodeResult]:
    try:
        return await geocoder.search(q, limit=5, proximity=None)
    except GeocodingError as exc:
        error_status = (
            status.HTTP_429_TOO_MANY_REQUESTS
            if exc.code == "provider_rate_limited"
            else status.HTTP_503_SERVICE_UNAVAILABLE
        )
        headers = (
            {"Retry-After": str(exc.retry_after_seconds)}
            if exc.retry_after_seconds
            else None
        )
        raise HTTPException(error_status, str(exc), headers=headers) from exc


@app.post("/v1/routes", response_model=SavedRouteResponse, status_code=status.HTTP_201_CREATED)
async def save_route(
    payload: SaveRouteRequest,
    user: CurrentUser = Depends(require_user),
    db: AsyncSession = Depends(get_db),
) -> SavedRouteResponse:
    candidate = payload.candidate
    route = SavedRoute(
        user_id=user.id,
        name=payload.name.strip(),
        activity=candidate.activity.value,
        start_label=candidate.start_label,
        start_lat=candidate.start.lat,
        start_lon=candidate.start.lon,
        requested_distance_m=candidate.requested_distance_m,
        actual_distance_m=candidate.distance_m,
        duration_s=candidate.duration_s,
        ascent_m=candidate.ascent_m,
        descent_m=candidate.descent_m,
        surface_preference=payload.surface_preference.value,
        hill_preference=payload.hill_preference.value,
        geometry=[point.model_dump() for point in candidate.geometry],
        handoff_waypoints=[point.model_dump() for point in candidate.handoff_waypoints],
        instructions=[item.model_dump() for item in candidate.instructions],
        surface_breakdown=candidate.surface_breakdown,
        fit_score=candidate.fit_score,
        fit_reasons=candidate.fit_reasons,
        warnings=[item.model_dump() for item in candidate.warnings],
        generation_id=candidate.generation_id,
        distance_quality=candidate.distance_quality.value,
        requested_preferences=candidate.requested_preferences.model_dump(mode="json"),
        applied_preferences=candidate.applied_preferences.model_dump(mode="json"),
        preferences_relaxed=candidate.preferences_relaxed,
    )
    db.add(route)
    await db.commit()
    await db.refresh(route)
    return serialize_route(route)


@app.get("/v1/routes", response_model=list[SavedRouteResponse])
async def list_routes(
    user: CurrentUser = Depends(require_user), db: AsyncSession = Depends(get_db)
) -> list[SavedRouteResponse]:
    routes = (
        await db.scalars(
            select(SavedRoute)
            .where(SavedRoute.user_id == user.id)
            .order_by(SavedRoute.created_at.desc())
        )
    ).all()
    return [serialize_route(route) for route in routes]


@app.get("/v1/routes/{route_id}", response_model=SavedRouteResponse)
async def get_route(
    route_id: str,
    user: CurrentUser = Depends(require_user),
    db: AsyncSession = Depends(get_db),
) -> SavedRouteResponse:
    return serialize_route(await owned_route(route_id, user, db))


@app.patch("/v1/routes/{route_id}", response_model=SavedRouteResponse)
async def update_route(
    route_id: str,
    payload: UpdateRouteRequest,
    user: CurrentUser = Depends(require_user),
    db: AsyncSession = Depends(get_db),
) -> SavedRouteResponse:
    route = await owned_route(route_id, user, db)
    route.name = payload.name.strip()
    await db.commit()
    await db.refresh(route)
    return serialize_route(route)


@app.delete("/v1/routes/{route_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_route(
    route_id: str,
    user: CurrentUser = Depends(require_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    route = await owned_route(route_id, user, db)
    await db.delete(route)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.post("/v1/routes/{route_id}/share", response_model=ShareResponse)
async def enable_share(
    route_id: str,
    request: Request,
    user: CurrentUser = Depends(require_user),
    db: AsyncSession = Depends(get_db),
) -> ShareResponse:
    route = await owned_route(route_id, user, db)
    token = secrets.token_urlsafe(24)
    route.share_enabled = True
    route.share_token_hash = hashlib.sha256(token.encode()).hexdigest()
    await db.commit()
    router_prefix = "/#" if settings.public_router_mode == "hash" else ""
    return ShareResponse(share_url=f"{public_web_url(request)}{router_prefix}/shared/{token}")


@app.delete("/v1/routes/{route_id}/share", status_code=status.HTTP_204_NO_CONTENT)
async def disable_share(
    route_id: str,
    user: CurrentUser = Depends(require_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    route = await owned_route(route_id, user, db)
    route.share_enabled = False
    route.share_token_hash = None
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


async def shared_route(token: str, db: AsyncSession) -> SavedRoute:
    digest = hashlib.sha256(token.encode()).hexdigest()
    route = await db.scalar(
        select(SavedRoute).where(
            SavedRoute.share_enabled.is_(True), SavedRoute.share_token_hash == digest
        )
    )
    if route is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Shared route not found")
    return route


@app.get("/v1/shared/{token}", response_model=SavedRouteResponse)
async def get_shared_route(token: str, db: AsyncSession = Depends(get_db)) -> SavedRouteResponse:
    return serialize_route(await shared_route(token, db))


@app.get("/v1/routes/{route_id}/gpx")
async def owner_gpx(
    route_id: str,
    user: CurrentUser = Depends(require_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    route = await owned_route(route_id, user, db)
    return Response(
        build_gpx(route),
        media_type="application/gpx+xml",
        headers={"Content-Disposition": f'attachment; filename="{safe_gpx_filename(route.name)}"'},
    )


@app.get("/v1/shared/{token}/gpx")
async def shared_gpx(token: str, db: AsyncSession = Depends(get_db)) -> Response:
    route = await shared_route(token, db)
    return Response(
        build_gpx(route),
        media_type="application/gpx+xml",
        headers={"Content-Disposition": f'attachment; filename="{safe_gpx_filename(route.name)}"'},
    )
