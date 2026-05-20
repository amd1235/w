"""Property-based tests using hypothesis.

These tests fuzz invariants that the example-based unit tests can only assert
by specific cases. They run as part of the regular unit test suite.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from hypothesis import given
from hypothesis import strategies as st

from wyckoff_cog.core.types import Symbol, Timeframe
from wyckoff_cog.market_data.models import OHLCVBar, ValidatedOHLCV
from wyckoff_cog.market_data.normalizer import normalize_ohlcv_row
from wyckoff_cog.market_data.validator import DataValidator

SAFE_PRICE = st.decimals(
    min_value=Decimal("0.0001"),
    max_value=Decimal("1000000"),
    allow_nan=False,
    allow_infinity=False,
    places=8,
)
SAFE_VOLUME = st.decimals(
    min_value=Decimal("0"),
    max_value=Decimal("1000000000"),
    allow_nan=False,
    allow_infinity=False,
    places=8,
)


@st.composite
def ohlcv_bar_strategy(draw: st.DrawFn) -> OHLCVBar:
    """Generate a random but valid OHLCV bar."""
    low = draw(SAFE_PRICE)
    high = draw(st.decimals(min_value=low, max_value=low + Decimal("100000"), places=8))
    open_p = draw(st.decimals(min_value=low, max_value=high, places=8))
    close_p = draw(st.decimals(min_value=low, max_value=high, places=8))
    volume = draw(SAFE_VOLUME)
    minute_offset = draw(st.integers(min_value=0, max_value=10_000_000))
    symbol = Symbol(exchange="binance", base="btc", quote="usdt")
    return OHLCVBar(
        symbol=symbol,
        timeframe=Timeframe.M1,
        open_time=datetime(2025, 1, 1, tzinfo=UTC) + timedelta(minutes=minute_offset),
        open=open_p,
        high=high,
        low=low,
        close=close_p,
        volume=volume,
    )


class TestOHLCVBarProperties:
    @given(bar=ohlcv_bar_strategy())
    def test_range_is_non_negative(self, bar: OHLCVBar) -> None:
        assert bar.range >= 0

    @given(bar=ohlcv_bar_strategy())
    def test_body_is_non_negative(self, bar: OHLCVBar) -> None:
        assert bar.body >= 0

    @given(bar=ohlcv_bar_strategy())
    def test_open_within_range(self, bar: OHLCVBar) -> None:
        assert bar.low <= bar.open <= bar.high

    @given(bar=ohlcv_bar_strategy())
    def test_close_within_range(self, bar: OHLCVBar) -> None:
        assert bar.low <= bar.close <= bar.high


class TestNormalizerProperties:
    @given(
        ts_ms=st.integers(min_value=0, max_value=2_000_000_000_000),
        o=SAFE_PRICE,
        v=SAFE_VOLUME,
    )
    def test_timestamp_round_trip(self, ts_ms: int, o: Decimal, v: Decimal) -> None:
        """Normalizing then reading back the timestamp yields the same instant."""
        symbol = Symbol(exchange="binance", base="btc", quote="usdt")
        # Build a flat bar with low/open/close/high all equal.
        bar = normalize_ohlcv_row(
            [ts_ms, o, o, o, o, v],
            symbol=symbol,
            timeframe=Timeframe.M1,
        )
        assert int(bar.open_time.timestamp() * 1000) == ts_ms


class TestValidatorDeterminism:
    """The validator MUST produce the same report for the same input."""

    def test_same_input_same_report(self) -> None:
        symbol = Symbol(exchange="binance", base="btc", quote="usdt")
        start = datetime(2025, 1, 1, tzinfo=UTC)

        def make_bars() -> list[OHLCVBar]:
            return [
                OHLCVBar(
                    symbol=symbol,
                    timeframe=Timeframe.M1,
                    open_time=start + timedelta(minutes=i),
                    open=Decimal(100 + i),
                    high=Decimal(110 + i),
                    low=Decimal(95 + i),
                    close=Decimal(105 + i),
                    volume=Decimal(10 + i),
                )
                for i in range(50)
            ]

        v = DataValidator()
        validated_a, report_a = v.validate(make_bars(), symbol=symbol, timeframe=Timeframe.M1)
        validated_b, report_b = v.validate(make_bars(), symbol=symbol, timeframe=Timeframe.M1)
        assert validated_a == validated_b
        assert report_a == report_b


class TestValidatedOHLCVRoundtrip:
    @given(
        count=st.integers(min_value=1, max_value=200),
        start_minute=st.integers(min_value=0, max_value=1000),
    )
    def test_contiguous_batch_length_invariant(self, count: int, start_minute: int) -> None:
        symbol = Symbol(exchange="binance", base="btc", quote="usdt")
        base = datetime(2025, 1, 1, tzinfo=UTC) + timedelta(minutes=start_minute)
        bars = tuple(
            OHLCVBar(
                symbol=symbol,
                timeframe=Timeframe.M1,
                open_time=base + timedelta(minutes=i),
                open=Decimal("100"),
                high=Decimal("110"),
                low=Decimal("95"),
                close=Decimal("105"),
                volume=Decimal("10"),
            )
            for i in range(count)
        )
        batch = ValidatedOHLCV(bars=bars)
        assert len(batch) == count
        assert batch.start == base
        assert batch.end == base + timedelta(minutes=count - 1)
