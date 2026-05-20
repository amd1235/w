from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from pydantic import ValidationError

from wyckoff_cog.core.types import Symbol, Timeframe
from wyckoff_cog.market_data.models import OHLCVBar, ValidatedOHLCV


@pytest.fixture
def btc_symbol() -> Symbol:
    return Symbol(exchange="binance", base="btc", quote="usdt")


@pytest.fixture
def start() -> datetime:
    return datetime(2025, 1, 1, tzinfo=UTC)


def _make_bar(
    *,
    symbol: Symbol,
    timeframe: Timeframe = Timeframe.M1,
    open_time: datetime,
    o: str = "100",
    h: str = "110",
    low: str = "95",
    c: str = "105",
    v: str = "10",
) -> OHLCVBar:
    return OHLCVBar(
        symbol=symbol,
        timeframe=timeframe,
        open_time=open_time,
        open=Decimal(o),
        high=Decimal(h),
        low=Decimal(low),
        close=Decimal(c),
        volume=Decimal(v),
    )


class TestOHLCVBar:
    def test_construction(self, btc_symbol: Symbol, start: datetime) -> None:
        bar = _make_bar(symbol=btc_symbol, open_time=start)
        assert bar.is_bullish
        assert not bar.is_bearish
        assert bar.range == Decimal("15")
        assert bar.body == Decimal("5")

    def test_naive_time_rejected(self, btc_symbol: Symbol) -> None:
        with pytest.raises(ValidationError, match="timezone-aware"):
            _make_bar(
                symbol=btc_symbol,
                open_time=datetime(2025, 1, 1),
            )

    def test_high_lower_than_low_rejected(self, btc_symbol: Symbol, start: datetime) -> None:
        with pytest.raises(ValidationError, match="high"):
            _make_bar(symbol=btc_symbol, open_time=start, h="50")

    def test_open_outside_range_rejected(self, btc_symbol: Symbol, start: datetime) -> None:
        with pytest.raises(ValidationError, match="open"):
            _make_bar(symbol=btc_symbol, open_time=start, o="200")

    def test_close_outside_range_rejected(self, btc_symbol: Symbol, start: datetime) -> None:
        with pytest.raises(ValidationError, match="close"):
            _make_bar(symbol=btc_symbol, open_time=start, c="200")

    def test_zero_price_rejected(self, btc_symbol: Symbol, start: datetime) -> None:
        with pytest.raises(ValidationError):
            _make_bar(symbol=btc_symbol, open_time=start, o="0")

    def test_negative_volume_rejected(self, btc_symbol: Symbol, start: datetime) -> None:
        with pytest.raises(ValidationError):
            _make_bar(symbol=btc_symbol, open_time=start, v="-1")

    def test_bearish_detection(self, btc_symbol: Symbol, start: datetime) -> None:
        bar = _make_bar(symbol=btc_symbol, open_time=start, o="105", c="100")
        assert bar.is_bearish
        assert not bar.is_bullish


class TestValidatedOHLCV:
    def test_contiguous_batch(self, btc_symbol: Symbol, start: datetime) -> None:
        bars = tuple(
            _make_bar(symbol=btc_symbol, open_time=start + timedelta(minutes=i)) for i in range(5)
        )
        batch = ValidatedOHLCV(bars=bars)
        assert len(batch) == 5
        assert batch.start == start
        assert batch.end == start + timedelta(minutes=4)
        assert batch.symbol == btc_symbol
        assert batch.timeframe == Timeframe.M1

    def test_empty_batch_rejected(self) -> None:
        with pytest.raises(ValidationError):
            ValidatedOHLCV(bars=())

    def test_non_contiguous_batch_rejected(self, btc_symbol: Symbol, start: datetime) -> None:
        bars = (
            _make_bar(symbol=btc_symbol, open_time=start),
            _make_bar(symbol=btc_symbol, open_time=start + timedelta(minutes=5)),
        )
        with pytest.raises(ValidationError, match="contiguous"):
            ValidatedOHLCV(bars=bars)

    def test_mixed_symbols_rejected(self, btc_symbol: Symbol, start: datetime) -> None:
        other = Symbol(exchange="binance", base="eth", quote="usdt")
        bars = (
            _make_bar(symbol=btc_symbol, open_time=start),
            _make_bar(symbol=other, open_time=start + timedelta(minutes=1)),
        )
        with pytest.raises(ValidationError, match="symbol"):
            ValidatedOHLCV(bars=bars)

    def test_mixed_timeframes_rejected(self, btc_symbol: Symbol, start: datetime) -> None:
        bars = (
            _make_bar(symbol=btc_symbol, timeframe=Timeframe.M1, open_time=start),
            _make_bar(
                symbol=btc_symbol,
                timeframe=Timeframe.M5,
                open_time=start + timedelta(minutes=1),
            ),
        )
        with pytest.raises(ValidationError, match="timeframe"):
            ValidatedOHLCV(bars=bars)
