from datetime import datetime
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Activity(StrEnum):
    RUNNING = "running"
    ROAD_BIKING = "road_biking"


class SurfacePreference(StrEnum):
    PAVED = "paved"
    MIXED = "mixed"
    TRAIL_FRIENDLY = "trail_friendly"


class HillPreference(StrEnum):
    AVOID = "avoid"
    NEUTRAL = "neutral"
    PREFER = "prefer"


class DistanceQuality(StrEnum):
    IDEAL = "ideal"
    ACCEPTABLE = "acceptable"
    FALLBACK = "fallback"


class RoutePreferences(BaseModel):
    surface_preference: SurfacePreference
    hill_preference: HillPreference


class RouteWarning(BaseModel):
    code: str
    message: str


class Coordinate(BaseModel):
    lat: Annotated[float, Field(ge=-90, le=90)]
    lon: Annotated[float, Field(ge=-180, le=180)]


class RouteInstruction(BaseModel):
    text: str
    distance_m: int = 0
    duration_s: int = 0
    sign: int = 0
    from_index: int = 0
    to_index: int = 0


class RouteCandidate(BaseModel):
    candidate_id: str
    generation_id: str
    activity: Activity
    start: Coordinate
    start_label: str | None = None
    requested_distance_m: Annotated[int, Field(gt=0)]
    distance_m: Annotated[int, Field(gt=0)]
    duration_s: Annotated[int, Field(ge=0)]
    ascent_m: Annotated[float, Field(ge=0)] = 0
    descent_m: Annotated[float, Field(ge=0)] = 0
    geometry: list[Coordinate]
    handoff_waypoints: list[Coordinate]
    instructions: list[RouteInstruction] = Field(default_factory=list)
    surface_breakdown: dict[str, float] = Field(default_factory=dict)
    fit_score: int = Field(ge=0, le=100)
    fit_reasons: list[str] = Field(default_factory=list)
    warnings: list[RouteWarning] = Field(default_factory=list)
    distance_quality: DistanceQuality
    requested_preferences: RoutePreferences
    applied_preferences: RoutePreferences
    preferences_relaxed: bool = False

    @field_validator("geometry")
    @classmethod
    def validate_geometry(cls, value: list[Coordinate]) -> list[Coordinate]:
        if not 2 <= len(value) <= 25_000:
            raise ValueError("route geometry must contain 2 to 25,000 points")
        return value


class GenerateRouteRequest(BaseModel):
    start: Coordinate
    start_label: str | None = Field(default=None, max_length=240)
    activity: Activity
    distance_m: int
    surface_preference: SurfacePreference
    hill_preference: HillPreference
    units: str = Field(default="metric", pattern="^(metric|imperial)$")

    @field_validator("distance_m")
    @classmethod
    def distance_for_activity(cls, value: int, info) -> int:
        activity = info.data.get("activity")
        minimum, maximum = (1_000, 50_000) if activity == Activity.RUNNING else (5_000, 200_000)
        if not minimum <= value <= maximum:
            raise ValueError(f"distance must be between {minimum} and {maximum} meters")
        return value


class GenerateRouteResponse(BaseModel):
    candidates: list[RouteCandidate]
    message: str | None = None


class ProviderQuotaStatus(BaseModel):
    provider: str
    daily_limit: float
    daily_reserve: float
    estimated_daily_used: float
    estimated_daily_remaining: float
    minute_limit: float
    minute_used: float
    reset_at: datetime
    retry_after_seconds: int | None = None


class SaveRouteRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    surface_preference: SurfacePreference
    hill_preference: HillPreference
    candidate: RouteCandidate


class UpdateRouteRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)


class SavedRouteResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    activity: Activity
    start: Coordinate
    start_label: str | None
    requested_distance_m: int
    distance_m: int
    duration_s: int
    ascent_m: float
    descent_m: float
    surface_preference: SurfacePreference
    hill_preference: HillPreference
    geometry: list[Coordinate]
    handoff_waypoints: list[Coordinate]
    instructions: list[RouteInstruction]
    surface_breakdown: dict[str, float]
    fit_score: int
    fit_reasons: list[str]
    warnings: list[RouteWarning]
    generation_id: str
    distance_quality: DistanceQuality
    requested_preferences: RoutePreferences
    applied_preferences: RoutePreferences
    preferences_relaxed: bool
    share_enabled: bool
    share_url: str | None = None
    created_at: datetime
    updated_at: datetime


class ShareResponse(BaseModel):
    share_url: str


class GeocodeResult(BaseModel):
    id: str
    label: str
    primary: str
    secondary: str
    coordinate: Coordinate
    place_type: str = "place"
    bbox: list[float] | None = None
