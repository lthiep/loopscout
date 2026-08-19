from datetime import UTC, date, datetime
from uuid import uuid4

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, Integer, String, Uuid
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utcnow() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    pass


class ProviderCreditUsage(Base):
    """Persist provider usage so development server reloads cannot reset the quota."""

    __tablename__ = "provider_credit_usage"

    provider: Mapped[str] = mapped_column(String(40), primary_key=True)
    day_utc: Mapped[date] = mapped_column(Date)
    credits_used: Mapped[float] = mapped_column(Float, default=0)
    recent_events: Mapped[list] = mapped_column(JSON, default=list)
    cooldown_until_epoch: Mapped[float | None] = mapped_column(Float, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class SavedRoute(Base):
    __tablename__ = "saved_routes"

    id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False), primary_key=True, default=lambda: str(uuid4())
    )
    user_id: Mapped[str] = mapped_column(Uuid(as_uuid=False), index=True)
    name: Mapped[str] = mapped_column(String(120))
    activity: Mapped[str] = mapped_column(String(24))
    start_label: Mapped[str | None] = mapped_column(String(240), nullable=True)
    start_lat: Mapped[float] = mapped_column(Float)
    start_lon: Mapped[float] = mapped_column(Float)
    requested_distance_m: Mapped[int] = mapped_column(Integer)
    actual_distance_m: Mapped[int] = mapped_column(Integer)
    duration_s: Mapped[int] = mapped_column(Integer)
    ascent_m: Mapped[float] = mapped_column(Float, default=0)
    descent_m: Mapped[float] = mapped_column(Float, default=0)
    surface_preference: Mapped[str] = mapped_column(String(24))
    hill_preference: Mapped[str] = mapped_column(String(24))
    geometry: Mapped[list] = mapped_column(JSON)
    handoff_waypoints: Mapped[list] = mapped_column(JSON)
    instructions: Mapped[list] = mapped_column(JSON)
    surface_breakdown: Mapped[dict] = mapped_column(JSON)
    fit_score: Mapped[int] = mapped_column(Integer)
    fit_reasons: Mapped[list] = mapped_column(JSON)
    warnings: Mapped[list] = mapped_column(JSON)
    generation_id: Mapped[str] = mapped_column(String(36), default="legacy")
    distance_quality: Mapped[str] = mapped_column(String(16), default="acceptable")
    requested_preferences: Mapped[dict] = mapped_column(JSON, default=dict)
    applied_preferences: Mapped[dict] = mapped_column(JSON, default=dict)
    preferences_relaxed: Mapped[bool] = mapped_column(Boolean, default=False)
    share_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    share_token_hash: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )
