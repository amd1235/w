from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

import pytest

from wyckoff_cog.core.types import Symbol, Timeframe
from wyckoff_cog.market_data.normalizer import (
    normalize_ohlcv_row,
    normalize_ohlcv_rows,
)


@pytest.fixture
def symbol() -> Symbol:
    return Symbol(exchange="binance", base="btc", quote="usdt")


class TestNormalizer:
    def test_row_normalization(self, symbol: Symbol) -> None:
        ts_ms = 1735689600000  # 2025-01-01T00:00:00 UTC
        row = [ts_ms, 100.0, 110.0, 95.0, 105.0, 12.345]
        bar = normalize_ohlcv_row(row, symbol=symbol, timeframe=Timeframe.M1)
        assert bar.open_time == datetime(2025, 1, 1, tzinfo=UTC)
        assert bar.open == Decimal("100.0")
        assert bar.high == Decimal("110.0")
        assert bar.low == Decimal("95.0")
        assert bar.close == Decimal("105.0")
        assert bar.volume == Decimal("12.345")

    def test_row_accepts_strings_and_ints(self, symbol: Symbol) -> None:
        row = ["1735689600000", "100", 110, "95", "105", "10"]
        bar = normalize_ohlcv_row(row, symbol=symbol, timeframe=Timeframe.M5)
        assert bar.timeframe == Timeframe.M5
        assert bar.open == Decimal("100")

    def test_wrong_row_length_rejected(self, symbol: Symbol) -> None:
        with pytest.raises(ValueError, match="6 elements"):
            normalize_ohlcv_row(
                [1735689600000, 100, 110, 95, 105],
                symbol=symbol,
                timeframe=Timeframe.M1,
            )

    def test_negative_timestamp_rejected(self, symbol: Symbol) -> None:
        with pytest.raises(ValueError, match="non-negative"):
            normalize_ohlcv_row(
                [-1, 100, 110, 95, 105, 10],
                symbol=symbol,
                timeframe=Timeframe.M1,
            )

    def test_rows_normalization(self, symbol: Symbol) -> None:
        rows = [
            [1735689600000, 100, 110, 95, 105, 10],
            [1735689660000, 105, 115, 100, 110, 12],
        ]
        bars = normalize_ohlcv_rows(rows, symbol=symbol, timeframe=Timeframe.M1)
        assert len(bars) == 2
        assert bars[0].open_time == datetime(2025, 1, 1, tzinfo=UTC)
        assert bars[1].open_time == datetime(2025, 1, 1, 0, 1, tzinfo=UTC)
