import asyncio
import math
import time
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from email.utils import parsedate_to_datetime

from sqlalchemy import select

from .database import SessionLocal
from .models import ProviderCreditUsage


class ProviderQuotaExceeded(RuntimeError):
    def __init__(self, message: str, *, retry_after_seconds: int, scope: str) -> None:
        super().__init__(message)
        self.retry_after_seconds = max(1, retry_after_seconds)
        self.scope = scope


@dataclass(frozen=True)
class ProviderQuotaSnapshot:
    daily_limit: float
    daily_reserve: float
    daily_used: float
    daily_remaining: float
    minute_limit: float
    minute_used: float
    reset_at: datetime
    retry_after_seconds: int | None


def parse_retry_after(value: str | None, *, default: int = 60) -> int:
    """Parse either form of Retry-After and always return a safe positive delay."""

    if not value:
        return default
    try:
        return max(1, math.ceil(float(value)))
    except ValueError:
        try:
            retry_at = parsedate_to_datetime(value)
            if retry_at.tzinfo is None:
                retry_at = retry_at.replace(tzinfo=UTC)
            return max(1, math.ceil((retry_at - datetime.now(UTC)).total_seconds()))
        except (TypeError, ValueError, OverflowError):
            return default


class ProviderCreditQuota:
    """Coordinate provider credits across routes, geocoding, and server reloads."""

    def __init__(
        self,
        *,
        provider: str,
        daily_limit: float,
        daily_reserve: float,
        minute_limit: float,
        max_concurrency: int,
        min_request_interval_seconds: float,
        initial_daily_used: float = 0,
        initial_daily_used_date: date | None = None,
        now: Callable[[], datetime] | None = None,
    ) -> None:
        if daily_limit <= 0 or minute_limit <= 0:
            raise ValueError("Provider credit limits must be positive")
        if not 0 <= daily_reserve < daily_limit:
            raise ValueError("Provider reserve must be below the daily limit")
        if max_concurrency < 1 or min_request_interval_seconds < 0:
            raise ValueError("Provider concurrency and interval settings are invalid")

        self.provider = provider
        self.daily_limit = daily_limit
        self.daily_reserve = daily_reserve
        self.minute_limit = minute_limit
        self.max_concurrency = max_concurrency
        self.min_request_interval_seconds = min_request_interval_seconds
        self.initial_daily_used = max(0, initial_daily_used)
        self.initial_daily_used_date = initial_daily_used_date
        self.now = now or (lambda: datetime.now(UTC))
        self._lock = asyncio.Lock()
        self._semaphore = asyncio.Semaphore(max_concurrency)
        self._last_request_started = 0.0

    async def start(self) -> None:
        """Create or refresh today's persistent quota ledger."""

        async with self._lock:
            async with SessionLocal.begin() as session:
                row = await self._locked_row(session)
                self._reset_for_today(row, self.now())

    @asynccontextmanager
    async def request(self, cost: float) -> AsyncIterator[None]:
        if cost <= 0:
            raise ValueError("Provider request cost must be positive")
        async with self._semaphore:
            # Waiting calls recheck the budget after earlier calls finish. This is
            # essential when an earlier response starts a provider-wide cooldown.
            await self._reserve(cost)
            elapsed = time.monotonic() - self._last_request_started
            delay = self.min_request_interval_seconds - elapsed
            if delay > 0:
                await asyncio.sleep(delay)
            self._last_request_started = time.monotonic()
            yield

    async def mark_rate_limited(self, retry_after_seconds: int) -> None:
        """Share a provider 429 cooldown with every endpoint using this API key."""

        now = self.now()
        cooldown_until = now.timestamp() + max(1, retry_after_seconds)
        async with self._lock:
            async with SessionLocal.begin() as session:
                row = await self._locked_row(session)
                self._reset_for_today(row, now)
                row.cooldown_until_epoch = max(row.cooldown_until_epoch or 0, cooldown_until)

    async def snapshot(self, *, next_request_cost: float = 0) -> ProviderQuotaSnapshot:
        now = self.now()
        async with self._lock:
            async with SessionLocal.begin() as session:
                row = await self._locked_row(session)
                self._reset_for_today(row, now)
                events = self._recent_events(row, now.timestamp())
                row.recent_events = events
                retry_after = self._cooldown_remaining(row, now.timestamp())
                usable_limit = self.daily_limit - self.daily_reserve
                if not retry_after and row.credits_used + next_request_cost > usable_limit:
                    retry_after = math.ceil((self._next_reset(now) - now).total_seconds())
                minute_used = sum(item["cost"] for item in events)
                if (
                    not retry_after
                    and next_request_cost
                    and minute_used + next_request_cost > self.minute_limit
                ):
                    retry_after = self._minute_retry_after(
                        events, next_request_cost, now.timestamp()
                    )
                return ProviderQuotaSnapshot(
                    daily_limit=self.daily_limit,
                    daily_reserve=self.daily_reserve,
                    daily_used=round(row.credits_used, 1),
                    daily_remaining=round(max(0, usable_limit - row.credits_used), 1),
                    minute_limit=self.minute_limit,
                    minute_used=round(minute_used, 1),
                    reset_at=self._next_reset(now),
                    retry_after_seconds=retry_after or None,
                )

    async def _reserve(self, cost: float) -> None:
        now = self.now()
        now_epoch = now.timestamp()
        async with self._lock:
            async with SessionLocal.begin() as session:
                row = await self._locked_row(session)
                self._reset_for_today(row, now)
                cooldown = self._cooldown_remaining(row, now_epoch)
                if cooldown:
                    raise ProviderQuotaExceeded(
                        "GraphHopper is cooling down after a rate-limit response.",
                        retry_after_seconds=cooldown,
                        scope="provider_cooldown",
                    )

                usable_limit = self.daily_limit - self.daily_reserve
                if row.credits_used + cost > usable_limit:
                    retry_after = math.ceil((self._next_reset(now) - now).total_seconds())
                    raise ProviderQuotaExceeded(
                        "The GraphHopper daily test budget has been reached.",
                        retry_after_seconds=retry_after,
                        scope="daily",
                    )

                events = self._recent_events(row, now_epoch)
                minute_used = sum(item["cost"] for item in events)
                if minute_used + cost > self.minute_limit:
                    retry_after = self._minute_retry_after(events, cost, now_epoch)
                    raise ProviderQuotaExceeded(
                        "The GraphHopper per-minute test budget has been reached.",
                        retry_after_seconds=retry_after,
                        scope="minute",
                    )

                events.append({"at": now_epoch, "cost": cost})
                row.recent_events = events
                # Reserve before the network call. Failed or cancelled requests therefore
                # cannot accidentally make the local estimate lower than provider usage.
                row.credits_used = round(row.credits_used + cost, 4)

    async def _locked_row(self, session) -> ProviderCreditUsage:
        row = await session.scalar(
            select(ProviderCreditUsage)
            .where(ProviderCreditUsage.provider == self.provider)
            .with_for_update()
        )
        if row is None:
            today = self.now().date()
            row = ProviderCreditUsage(
                provider=self.provider,
                day_utc=today,
                credits_used=self._initial_usage(today),
                recent_events=[],
            )
            session.add(row)
        return row

    def _reset_for_today(self, row: ProviderCreditUsage, now: datetime) -> None:
        today = now.date()
        if row.day_utc != today:
            row.day_utc = today
            row.credits_used = self._initial_usage(today)
            row.recent_events = []
            row.cooldown_until_epoch = None
        elif self.initial_daily_used_date == today:
            # A dashboard baseline may be higher than usage recorded by this app.
            row.credits_used = max(row.credits_used, self.initial_daily_used)

    def _initial_usage(self, day: date) -> float:
        return self.initial_daily_used if self.initial_daily_used_date == day else 0

    @staticmethod
    def _recent_events(row: ProviderCreditUsage, now_epoch: float) -> list[dict[str, float]]:
        return [
            {"at": float(item["at"]), "cost": float(item["cost"])}
            for item in (row.recent_events or [])
            if float(item.get("at", 0)) > now_epoch - 60
            and float(item.get("cost", 0)) > 0
        ]

    def _minute_retry_after(
        self, events: list[dict[str, float]], requested_cost: float, now_epoch: float
    ) -> int:
        remaining_usage = sum(item["cost"] for item in events)
        for item in sorted(events, key=lambda event: event["at"]):
            remaining_usage -= item["cost"]
            if remaining_usage + requested_cost <= self.minute_limit:
                return max(1, math.ceil(item["at"] + 60 - now_epoch))
        return 60

    @staticmethod
    def _cooldown_remaining(row: ProviderCreditUsage, now_epoch: float) -> int:
        if not row.cooldown_until_epoch or row.cooldown_until_epoch <= now_epoch:
            row.cooldown_until_epoch = None
            return 0
        return math.ceil(row.cooldown_until_epoch - now_epoch)

    @staticmethod
    def _next_reset(now: datetime) -> datetime:
        return datetime.combine(now.date() + timedelta(days=1), datetime.min.time(), tzinfo=UTC)
