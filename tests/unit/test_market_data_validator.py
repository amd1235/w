from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from wyckoff_cog.core.types import Symbol, Timeframe
from wyckoff_cog.market_data.models import OHLCVBar
from wyckoff_cog.market_data.validator import DataValidator


@pytest.fixture
def symbol() -> Symbol:
    return Symbol(exchange="binance", base="btc", quote="usdt")


@pytest.fixture
def start() -> datetime:
    return datetime(2025, 1, 1, tzinfo=UTC)


def _bar(
    symbol: Symbol,
    open_time: datetime,
    *,
    timeframe: Timeframe = Timeframe.M1,
    range_high: str = "110",
    range_low: str = "95",
) -> OHLCVBar:
    return OHLCVBar(
        symbol=symbol,
        timeframe=timeframe,
        open_time=open_time,
        open=Decimal("100"),
        high=Decimal(range_high),
        low=Decimal(range_low),
        close=Decimal("105"),
        volume=Decimal("10"),
    )


class TestDataValidator:
    def test_clean_data_passes(self, symbol: Symbol, start: datetime) -> None:
        bars = [_bar(symbol, start + timedelta(minutes=i)) for i in range(20)]
        v = DataValidator()
        validated, report = v.validate(bars, symbol=symbol, timeframe=Timeframe.M1)
        assert validated is not None
        assert len(validated) == 20
        assert report.is_clean
        assert report.accepted_count == 20

    def test_duplicates_removed(self, symbol: Symbol, start: datetime) -> None:
        bars = [
            _bar(symbol, start),
            _bar(symbol, start),  # duplicate timestamp
            _bar(symbol, start + timedelta(minutes=1)),
        ]
        v = DataValidator()
        validated, report = v.validate(bars, symbol=symbol, timeframe=Timeframe.M1)
        assert validated is not None
        assert len(validated) == 2
        assert report.duplicates_removed == 1

    def test_gaps_detected_not_filled(self, symbol: Symbol, start: datetime) -> None:
        bars = [
            _bar(symbol, start),
            _bar(symbol, start + timedelta(minutes=1)),
            _bar(symbol, start + timedelta(minutes=5)),  # 3-minute gap
            _bar(symbol, start + timedelta(minutes=6)),
        ]
        v = DataValidator()
        validated, report = v.validate(bars, symbol=symbol, timeframe=Timeframe.M1)
        # Longest contiguous run is 2 bars
        assert validated is not None
        assert len(validated) == 2
        assert len(report.gaps) == 1
        assert report.gaps[0].missing_bars == 3

    def test_wrong_timeframe_filtered(self, symbol: Symbol, start: datetime) -> None:
        bars = [
            _bar(symbol, start, timeframe=Timeframe.M1),
            _bar(symbol, start + timedelta(minutes=5), timeframe=Timeframe.M5),
        ]
        v = DataValidator()
        validated, report = v.validate(bars, symbol=symbol, timeframe=Timeframe.M1)
        assert validated is not None
        assert len(validated) == 1
        assert report.invalid_count == 1

    def test_wrong_symbol_filtered(self, symbol: Symbol, start: datetime) -> None:
        other = Symbol(exchange="binance", base="eth", quote="usdt")
        bars = [
            _bar(symbol, start),
            _bar(other, start + timedelta(minutes=1)),
        ]
        v = DataValidator()
        validated, report = v.validate(bars, symbol=symbol, timeframe=Timeframe.M1)
        assert validated is not None
        assert len(validated) == 1
        assert report.invalid_count == 1

    def test_outlier_flagged_not_removed(self, symbol: Symbol, start: datetime) -> None:
        # 20 normal bars + 1 with extreme range
        bars = [_bar(symbol, start + timedelta(minutes=i)) for i in range(20)]
        bars.append(
            _bar(
                symbol,
                start + timedelta(minutes=20),
                range_high="10000",
                range_low="50",
            )
        )
        v = DataValidator(outlier_z_threshold=2.5)
        validated, report = v.validate(bars, symbol=symbol, timeframe=Timeframe.M1)
        assert validated is not None
        # Outlier is still IN the validated set — just flagged.
        assert len(validated) == 21
        assert len(report.outliers) >= 1

    def test_invalid_threshold_rejected(self) -> None:
        with pytest.raises(ValueError, match=">"):
            DataValidator(outlier_z_threshold=0)

    def test_empty_input_returns_none(self, symbol: Symbol) -> None:
        v = DataValidator()
        validated, report = v.validate([], symbol=symbol, timeframe=Timeframe.M1)
        assert validated is None
        assert report.accepted_count == 0
        assert report.is_clean
