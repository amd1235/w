"""Market-data events published on the event bus."""

from __future__ import annotations

from typing import ClassVar

from wyckoff_cog.core.events import DomainEvent
from wyckoff_cog.market_data.models import OHLCVBar, ValidatedOHLCV


class OHLCVBarEvent(DomainEvent):
    """A single validated OHLCV bar."""

    event_type: ClassVar[str] = "market_data.ohlcv_bar"
    bar: OHLCVBar


class OHLCVBatchEvent(DomainEvent):
    """A contiguous validated batch of OHLCV bars (e.g. a historical backfill)."""

    event_type: ClassVar[str] = "market_data.ohlcv_batch"
    batch: ValidatedOHLCV
