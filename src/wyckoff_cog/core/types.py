"""Common value types used across the cognitive pipeline.

All types are immutable, hashable, and validated at construction time.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Final

from pydantic import Field, field_validator

from wyckoff_cog.core.validation import ImmutableModel


class Timeframe(StrEnum):
    """Canonical timeframes supported by the system.

    Values follow the standard exchange notation (CCXT compatible).
    """

    M1 = "1m"
    M5 = "5m"
    M15 = "15m"
    M30 = "30m"
    H1 = "1h"
    H4 = "4h"
    D1 = "1d"
    W1 = "1w"

    @property
    def seconds(self) -> int:
        """Duration of the timeframe in seconds."""
        return _TIMEFRAME_SECONDS[self]


_TIMEFRAME_SECONDS: Final[dict[Timeframe, int]] = {
    Timeframe.M1: 60,
    Timeframe.M5: 5 * 60,
    Timeframe.M15: 15 * 60,
    Timeframe.M30: 30 * 60,
    Timeframe.H1: 60 * 60,
    Timeframe.H4: 4 * 60 * 60,
    Timeframe.D1: 24 * 60 * 60,
    Timeframe.W1: 7 * 24 * 60 * 60,
}


class Symbol(ImmutableModel):
    """A trading symbol (e.g. BTC/USDT on Binance).

    The base/quote convention follows CCXT — base is the asset being traded,
    quote is the asset it is priced in.
    """

    exchange: str = Field(min_length=1, max_length=32)
    base: str = Field(min_length=1, max_length=16)
    quote: str = Field(min_length=1, max_length=16)

    @field_validator("exchange", "base", "quote")
    @classmethod
    def _normalize_case(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("symbol component must not be empty")
        return normalized.upper()

    @property
    def pair(self) -> str:
        """The canonical pair string (e.g. 'BTC/USDT')."""
        return f"{self.base}/{self.quote}"

    @property
    def canonical(self) -> str:
        """The exchange-qualified canonical identifier (e.g. 'BINANCE:BTC/USDT')."""
        return f"{self.exchange}:{self.pair}"

    def __str__(self) -> str:
        return self.canonical

    def __hash__(self) -> int:
        return hash((self.exchange, self.base, self.quote))
