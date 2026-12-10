from datetime import date
from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"
    database_url: str = "sqlite+aiosqlite:///./loopscout.db"
    graphhopper_api_key: str = Field(default="", validation_alias="GRAPHOPPER_API_KEY")
    graphhopper_base_url: str = Field(
        default="https://graphhopper.com/api/1", validation_alias="GRAPHOPPER_BASE_URL"
    )
    maptiler_api_key: str = Field(default="", validation_alias="MAPTILER_API_KEY")
    maptiler_base_url: str = Field(
        default="https://api.maptiler.com", validation_alias="MAPTILER_BASE_URL"
    )
    supabase_url: str = ""
    supabase_jwt_audience: str = "authenticated"
    dev_auth_enabled: bool = False
    cors_origins: str = "http://localhost:5173"
    public_web_url: str = ""
    public_router_mode: Literal["browser", "hash"] = "browser"
    # GraphHopper free-plan safeguards. Round-trip routing costs 2 credits and
    # default geocoding costs 0.3 credits per provider request.
    graphhopper_daily_credit_limit: float = Field(
        default=500, validation_alias="GRAPHOPPER_DAILY_CREDIT_LIMIT"
    )
    graphhopper_daily_credit_reserve: float = Field(
        default=25, validation_alias="GRAPHOPPER_DAILY_CREDIT_RESERVE"
    )
    graphhopper_minute_credit_limit: float = Field(
        default=12, validation_alias="GRAPHOPPER_MINUTE_CREDIT_LIMIT"
    )
    graphhopper_round_trip_credit_cost: float = Field(
        default=2, validation_alias="GRAPHOPPER_ROUND_TRIP_CREDIT_COST"
    )
    graphhopper_geocode_credit_cost: float = Field(
        default=0.3, validation_alias="GRAPHOPPER_GEOCODE_CREDIT_COST"
    )
    graphhopper_max_concurrency: int = Field(
        default=1, validation_alias="GRAPHOPPER_MAX_CONCURRENCY"
    )
    graphhopper_min_request_interval_seconds: float = Field(
        default=0.5, validation_alias="GRAPHOPPER_MIN_REQUEST_INTERVAL_SECONDS"
    )
    graphhopper_credits_used_today: float = Field(
        default=0, validation_alias="GRAPHOPPER_CREDITS_USED_TODAY"
    )
    graphhopper_credits_used_date: date | None = Field(
        default=None, validation_alias="GRAPHOPPER_CREDITS_USED_DATE"
    )

    @property
    def allowed_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def use_mock_routing(self) -> bool:
        return not self.graphhopper_api_key


@lru_cache
def get_settings() -> Settings:
    return Settings()
