"""Market Data Layer (Phase 1).

Responsibilities:
- Fetch raw OHLCV data from exchanges (via CCXT).
- Normalize across exchanges into a canonical schema.
- Validate integrity (duplicates, gaps, schema, outliers).
- Emit `OHLCVBarEvent` / `OHLCVBatchEvent` on the event bus.

Strict scope: this layer does NOT compute indicators, observations, or any
form of cognition. It only produces clean, validated, canonical market data.
"""

from wyckoff_cog.market_data.events import OHLCVBarEvent, OHLCVBatchEvent
from wyckoff_cog.market_data.historical import HistoricalDataFetcher
from wyckoff_cog.market_data.models import OHLCVBar, ValidatedOHLCV
from wyckoff_cog.market_data.normalizer import normalize_ohlcv_row, normalize_ohlcv_rows
from wyckoff_cog.market_data.validator import (
    DataIntegrityError,
    DataValidator,
    ValidationReport,
)

__all__ = [
    "DataIntegrityError",
    "DataValidator",
    "HistoricalDataFetcher",
    "OHLCVBar",
    "OHLCVBarEvent",
    "OHLCVBatchEvent",
    "ValidatedOHLCV",
    "ValidationReport",
    "normalize_ohlcv_row",
    "normalize_ohlcv_rows",
]
