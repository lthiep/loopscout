import asyncio
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from app.database import engine
from app.models import Base
from app.provider_quota import ProviderCreditQuota, ProviderQuotaExceeded, parse_retry_after


async def build_quota(
    provider: str,
    now: list[datetime],
    *,
    minute_limit: float = 6,
) -> ProviderCreditQuota:
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    quota = ProviderCreditQuota(
        provider=provider,
        daily_limit=500,
        daily_reserve=25,
        minute_limit=minute_limit,
        max_concurrency=1,
        min_request_interval_seconds=0,
        initial_daily_used=141.5,
        initial_daily_used_date=now[0].date(),
        now=lambda: now[0],
    )
    await quota.start()
    return quota


@pytest.mark.asyncio
async def test_quota_persists_daily_usage_and_limits_rolling_minute() -> None:
    current = [datetime(2026, 8, 19, 21, 0, tzinfo=UTC)]
    provider = f"quota-test-{uuid4()}"
    quota = await build_quota(provider, current)

    for _ in range(3):
        async with quota.request(2):
            pass

    snapshot = await quota.snapshot(next_request_cost=2)
    assert snapshot.daily_used == 147.5
    assert snapshot.minute_used == 6
    assert snapshot.retry_after_seconds == 60

    with pytest.raises(ProviderQuotaExceeded) as error:
        async with quota.request(2):
            pass
    assert error.value.scope == "minute"
    assert error.value.retry_after_seconds == 60

    reloaded = await build_quota(provider, current)
    persisted = await reloaded.snapshot()
    assert persisted.daily_used == 147.5
    assert persisted.minute_used == 6


@pytest.mark.asyncio
async def test_quota_resets_at_utc_midnight_and_persists_provider_cooldown() -> None:
    current = [datetime(2026, 8, 19, 23, 59, tzinfo=UTC)]
    quota = await build_quota(f"quota-test-{uuid4()}", current, minute_limit=12)

    await quota.mark_rate_limited(30)
    with pytest.raises(ProviderQuotaExceeded, match="cooling down") as error:
        async with quota.request(0.3):
            pass
    assert error.value.retry_after_seconds == 30

    current[0] += timedelta(minutes=2)
    snapshot = await quota.snapshot()
    assert snapshot.daily_used == 0
    assert snapshot.minute_used == 0
    assert snapshot.retry_after_seconds is None


def test_retry_after_parser_supports_seconds_and_rejects_invalid_values() -> None:
    assert parse_retry_after("2.1") == 3
    assert parse_retry_after("not-a-date", default=45) == 45


@pytest.mark.asyncio
async def test_queued_request_rechecks_cooldown_before_reserving_credits() -> None:
    current = [datetime(2026, 8, 19, 21, 0, tzinfo=UTC)]
    quota = await build_quota(f"quota-test-{uuid4()}", current, minute_limit=12)
    first_started = asyncio.Event()
    release_first = asyncio.Event()

    async def first_request() -> None:
        async with quota.request(2):
            first_started.set()
            await release_first.wait()
            await quota.mark_rate_limited(30)

    async def queued_request() -> None:
        await first_started.wait()
        async with quota.request(2):
            pass

    first = asyncio.create_task(first_request())
    queued = asyncio.create_task(queued_request())
    await first_started.wait()
    release_first.set()
    await first

    with pytest.raises(ProviderQuotaExceeded, match="cooling down"):
        await queued
    snapshot = await quota.snapshot()
    assert snapshot.daily_used == 143.5
