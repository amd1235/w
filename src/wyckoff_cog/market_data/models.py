"""Canonical OHLCV data models.

All exchange-specific representations are normalized into these types before
they reach any other layer. Models are immutable and strictly validated.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import Field, field_validator, model_validator

from wyckoff_cog.core.types import Symbol, Timeframe
from wyckoff_cog.core.validation import ImmutableModel


class OHLCVBar(ImmutableModel):
    """A single OHLCV bar in canonical form.

    Prices are `Decimal` to avoid floating-point drift in comparisons and
    aggregations. Volume is `Decimal` because crypto volumes can have
    arbitrary precision.
    """

    symbol: Symbol
    timeframe: Timeframe
    open_time: datetime
    open: Decimal = Field(gt=0)
    high: Decimal = Field(gt=0)
    low: Decimal = Field(gt=0)
    close: Decimal = Field(gt=0)
    volume: Decimal = Field(ge=0)

    @field_validator("open_time")
    @classmethod
    def _require_tzaware(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            raise ValueError("OHLCV bar open_time must be timezone-aware")
        return value

    @model_validator(mode="after")
    def _validate_price_bounds(self) -> OHLCVBar:
        if self.high < self.low:
            raise ValueError(f"high ({self.high}) must be >= low ({self.low})")
        if self.open > self.high or self.open < self.low:
            raise ValueError(
                f"open ({self.open}) must be within [low={self.low}, high={self.high}]"
            )
        if self.close > self.high or self.close < self.low:
            raise ValueError(
                f"close ({self.close}) must be within [low={self.low}, high={self.high}]"
            )
        return self

    @property
    def close_time(self) -> datetime:
        """End of the bar's time window (exclusive)."""
        return self.open_time.fromtimestamp(
            self.open_time.timestamp() + self.timeframe.seconds,
            tz=self.open_time.tzinfo,
        )

    @property
    def range(self) -> Decimal:
        """High - Low."""
        return self.high - self.low

    @property
    def body(self) -> Decimal:
        """|Close - Open|."""
        return abs(self.close - self.open)

    @property
    def is_bullish(self) -> bool:
        return self.close > self.open

    @property
    def is_bearish(self) -> bool:
        return self.close < self.open


class ValidatedOHLCV(ImmutableModel):
    """A contiguous, validated batch of OHLCV bars for a single (symbol, timeframe).

    Invariants enforced at construction:
    - All bars share the same `symbol` and `timeframe`.
    - `open_time` values are strictly monotonic increasing.
    - The gap between consecutive `open_time`s equals `timeframe.seconds`.

    Use `DataValidator` if you need to produce one of these from raw data —
    it will flag and reject violations explicitly.
    """

    bars: tuple[OHLCVBar, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _validate_contiguity(self) -> ValidatedOHLCV:
        first = self.bars[0]
        expected_seconds = first.timeframe.seconds
        for idx, bar in enumerate(self.bars[1:], start=1):
            if bar.symbol != first.symbol:
                raise ValueError(f"bar[{idx}] symbol {bar.symbol} != batch symbol {first.symbol}")
            if bar.timeframe != first.timeframe:
                raise ValueError(
                    f"bar[{idx}] timeframe {bar.timeframe} != batch timeframe {first.timeframe}"
                )
            prev = self.bars[idx - 1]
            delta = (bar.open_time - prev.open_time).total_seconds()
            if delta != expected_seconds:
                raise ValueError(
                    f"bar[{idx}] is not contiguous with previous: "
                    f"expected {expected_seconds}s gap, got {delta}s"
                )
        return self

    @property
    def symbol(self) -> Symbol:
        return self.bars[0].symbol

    @property
    def timeframe(self) -> Timeframe:
        return self.bars[0].timeframe

    @property
    def start(self) -> datetime:
        return self.bars[0].open_time

    @property
    def end(self) -> datetime:
        return self.bars[-1].open_time

    def __len__(self) -> int:
        return len(self.bars)
