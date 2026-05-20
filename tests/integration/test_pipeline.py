"""Integration tests for the Phase 1 pipeline.

These tests run the full normalize → validate → event publish pipeline using
an in-memory fake CCXT client. They are deterministic and require no network.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING

import pytest

from wyckoff_cog.core.clock import ReplayClock
from wyckoff_cog.core.event_bus import EventBus
from wyckoff_cog.core.events import DomainEvent
from wyckoff_cog.core.replay import InMemoryEventLog, ReplayEngine
from wyckoff_cog.core.types import Symbol, Timeframe
from wyckoff_cog.market_data.events import OHLCVBatchEvent
from wyckoff_cog.market_data.historical import HistoricalDataFetcher

if TYPE_CHECKING:
    from collections.abc import Sequence
    from typing import Any

    from wyckoff_cog.core.events import EventEnvelope


class _FakeCCXTClient:
    def __init__(self, rows: list[list[float]]) -> None:
        self._rows = rows

    def fetch_ohlcv(
        self,
        symbol: str,
        timeframe: str,
        since: int | None = None,
        limit: int | None = None,
        params: dict[str, Any] | None = None,
    ) -> Sequence[Sequence[float | int]]:
        return self._rows


pytestmark = pytest.mark.integration


async def test_fetch_validate_publish_replay_pipeline() -> None:
    """End-to-end Phase 1 pipeline: fetch → validate → publish → record → replay.

    The replayed run must produce exactly the same `OHLCVBatchEvent` payloads
    in the same order as the live run — the core determinism guarantee of
    the system.
    """
    symbol = Symbol(exchange="binance", base="btc", quote="usdt")
    start_ms = int(datetime(2025, 1, 1, tzinfo=UTC).timestamp() * 1000)
    rows = [[start_ms + i * 60_000, 100 + i, 110 + i, 95 + i, 105 + i, 10 + i] for i in range(20)]

    # Phase 1: live fetch + publish + record.
    live_clock = ReplayClock(start=datetime(2025, 1, 1, tzinfo=UTC))
    live_bus: EventBus[DomainEvent] = EventBus(clock=live_clock, source="market_data")
    log: InMemoryEventLog = InMemoryEventLog()

    async def recorder(env: EventEnvelope[DomainEvent]) -> None:
        await log.append(env)

    live_bus.subscribe(OHLCVBatchEvent, recorder)

    fetcher = HistoricalDataFetcher(_FakeCCXTClient(rows), request_delay_seconds=0)
    validated, report = await fetcher.fetch(
        symbol=symbol,
        timeframe=Timeframe.M1,
        since=datetime(2025, 1, 1, tzinfo=UTC),
        limit=20,
    )
    assert validated is not None
    assert report.is_clean
    await live_bus.publish(OHLCVBatchEvent(batch=validated))
    assert len(log) == 1

    # Phase 2: replay through a fresh bus + clock.
    replay_clock = ReplayClock(start=datetime(2025, 1, 1, tzinfo=UTC))
    replay_bus: EventBus[DomainEvent] = EventBus(clock=replay_clock, source="replay")
    replayed_batches: list[OHLCVBatchEvent] = []

    async def collect(env: EventEnvelope[OHLCVBatchEvent]) -> None:
        replayed_batches.append(env.payload)

    replay_bus.subscribe(OHLCVBatchEvent, collect)

    engine = ReplayEngine(bus=replay_bus, clock=replay_clock)
    count = await engine.run(log)

    assert count == 1
    assert len(replayed_batches) == 1
    assert replayed_batches[0].batch == validated
