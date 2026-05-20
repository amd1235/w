from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any

import pytest

from wyckoff_cog.core.types import Symbol, Timeframe
from wyckoff_cog.market_data.historical import HistoricalDataFetcher

if TYPE_CHECKING:
    from collections.abc import Sequence


class _FakeCCXTClient:
    """In-memory stand-in for a CCXT client."""

    def __init__(self, rows: Sequence[Sequence[float | int]]) -> None:
        self._rows = list(rows)
        self.calls: list[dict[str, Any]] = []

    def fetch_ohlcv(
        self,
        symbol: str,
        timeframe: str,
        since: int | None = None,
        limit: int | None = None,
        params: dict[str, Any] | None = None,
    ) -> Sequence[Sequence[float | int]]:
        self.calls.append(
            {
                "symbol": symbol,
                "timeframe": timeframe,
                "since": since,
                "limit": limit,
                "params": params,
            }
        )
        return self._rows


@pytest.fixture
def symbol() -> Symbol:
    return Symbol(exchange="binance", base="btc", quote="usdt")


def _build_rows(start_ms: int, count: int, step_ms: int = 60_000) -> list[list[float]]:
    return [
        [start_ms + i * step_ms, 100.0 + i, 110.0 + i, 95.0 + i, 105.0 + i, 10.0 + i]
        for i in range(count)
    ]


class TestHistoricalDataFetcher:
    async def test_happy_path(self, symbol: Symbol) -> None:
        rows = _build_rows(1735689600000, 10)
        client = _FakeCCXTClient(rows)
        fetcher = HistoricalDataFetcher(client, request_delay_seconds=0)

        validated, report = await fetcher.fetch(
            symbol=symbol,
            timeframe=Timeframe.M1,
            since=datetime(2025, 1, 1, tzinfo=UTC),
            limit=10,
        )

        assert validated is not None
        assert len(validated) == 10
        assert report.is_clean
        assert len(client.calls) == 1
        assert client.calls[0]["symbol"] == "BTC/USDT"
        assert client.calls[0]["timeframe"] == "1m"

    async def test_since_passed_in_ms(self, symbol: Symbol) -> None:
        rows = _build_rows(1735689600000, 3)
        client = _FakeCCXTClient(rows)
        fetcher = HistoricalDataFetcher(client, request_delay_seconds=0)

        since = datetime(2025, 1, 1, tzinfo=UTC)
        await fetcher.fetch(symbol=symbol, timeframe=Timeframe.M1, since=since, limit=3)
        assert client.calls[0]["since"] == int(since.timestamp() * 1000)

    async def test_zero_limit_rejected(self, symbol: Symbol) -> None:
        client = _FakeCCXTClient([])
        fetcher = HistoricalDataFetcher(client, request_delay_seconds=0)
        with pytest.raises(ValueError):
            await fetcher.fetch(symbol=symbol, timeframe=Timeframe.M1, limit=0)

    async def test_gaps_surfaced(self, symbol: Symbol) -> None:
        # 5 contiguous + 1 skipped + 3 contiguous = should detect a gap
        good_rows = _build_rows(1735689600000, 5)
        more_rows = _build_rows(1735689600000 + 6 * 60_000, 3)
        client = _FakeCCXTClient([*good_rows, *more_rows])
        fetcher = HistoricalDataFetcher(client, request_delay_seconds=0)

        validated, report = await fetcher.fetch(symbol=symbol, timeframe=Timeframe.M1, limit=10)

        # Longest contiguous run is 5
        assert validated is not None
        assert len(validated) == 5
        assert len(report.gaps) == 1
        assert report.gaps[0].missing_bars == 1

    async def test_relative_volume_unused_imports(self, symbol: Symbol) -> None:
        # Smoke test that an empty fetch surfaces a None validated batch.
        client = _FakeCCXTClient([])
        fetcher = HistoricalDataFetcher(client, request_delay_seconds=0)
        validated, report = await fetcher.fetch(symbol=symbol, timeframe=Timeframe.M1, limit=5)
        assert validated is None
        assert report.accepted_count == 0


_UNUSED = timedelta(seconds=0)  # silence unused-import warning
