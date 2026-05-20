"""Shared test fixtures."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

import pytest

from wyckoff_cog.core.clock import ReplayClock
from wyckoff_cog.core.event_bus import EventBus
from wyckoff_cog.core.types import Symbol, Timeframe
from wyckoff_cog.market_data.models import OHLCVBar

if TYPE_CHECKING:
    from wyckoff_cog.core.events import DomainEvent


@pytest.fixture
def fixed_start() -> datetime:
    return datetime(2025, 1, 1, 0, 0, 0, tzinfo=UTC)


@pytest.fixture
def replay_clock(fixed_start: datetime) -> ReplayClock:
    return ReplayClock(start=fixed_start)


@pytest.fixture
def bus(replay_clock: ReplayClock) -> EventBus[DomainEvent]:
    return EventBus(clock=replay_clock, source="test")


@pytest.fixture
def btc_symbol() -> Symbol:
    return Symbol(exchange="binance", base="btc", quote="usdt")


@pytest.fixture
def btc_1m_bar(btc_symbol: Symbol, fixed_start: datetime) -> OHLCVBar:
    return OHLCVBar(
        symbol=btc_symbol,
        timeframe=Timeframe.M1,
        open_time=fixed_start,
        open=Decimal("100"),
        high=Decimal("110"),
        low=Decimal("95"),
        close=Decimal("105"),
        volume=Decimal("10"),
    )
