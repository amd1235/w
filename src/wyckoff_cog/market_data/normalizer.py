"""Data normalization: convert raw exchange responses into canonical `OHLCVBar`s.

This layer makes no judgments about the data — it only translates schemas.
Validation (duplicates, gaps, outliers) happens in `validator.py`.
"""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from wyckoff_cog.market_data.models import OHLCVBar

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from wyckoff_cog.core.types import Symbol, Timeframe


def _to_decimal(value: float | int | str | Decimal) -> Decimal:
    """Convert any numeric input to Decimal without precision loss.

    Floats are converted via `str()` first to avoid binary representation drift.
    """
    if isinstance(value, Decimal):
        return value
    if isinstance(value, str):
        return Decimal(value)
    if isinstance(value, int):
        return Decimal(value)
    return Decimal(str(value))


def normalize_ohlcv_row(
    row: Sequence[float | int | str | Decimal],
    *,
    symbol: Symbol,
    timeframe: Timeframe,
) -> OHLCVBar:
    """Normalize a single CCXT-style OHLCV row into a canonical `OHLCVBar`.

    CCXT returns rows as `[timestamp_ms, open, high, low, close, volume]`.

    Raises ValueError if the row shape is invalid.
    """
    if len(row) != 6:
        raise ValueError(f"CCXT OHLCV row must have 6 elements, got {len(row)}")
    timestamp_ms = int(row[0])
    if timestamp_ms < 0:
        raise ValueError(f"OHLCV timestamp must be non-negative, got {timestamp_ms}")
    open_time = datetime.fromtimestamp(timestamp_ms / 1000, tz=UTC)
    return OHLCVBar(
        symbol=symbol,
        timeframe=timeframe,
        open_time=open_time,
        open=_to_decimal(row[1]),
        high=_to_decimal(row[2]),
        low=_to_decimal(row[3]),
        close=_to_decimal(row[4]),
        volume=_to_decimal(row[5]),
    )


def normalize_ohlcv_rows(
    rows: Iterable[Sequence[float | int | str | Decimal]],
    *,
    symbol: Symbol,
    timeframe: Timeframe,
) -> list[OHLCVBar]:
    """Normalize an iterable of CCXT-style OHLCV rows."""
    return [normalize_ohlcv_row(row, symbol=symbol, timeframe=timeframe) for row in rows]
