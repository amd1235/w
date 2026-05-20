"""Historical OHLCV fetcher backed by CCXT.

This module talks to exchanges via CCXT to retrieve historical OHLCV data,
normalizes it, validates it, and (optionally) publishes events to the bus.

Network calls are wrapped in `anyio.to_thread.run_sync` because CCXT's
synchronous client is not asyncio-native. (CCXT also ships an async
client, but its API stability is weaker; the sync client over a thread
is adequate for historical backfills.)
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol

import anyio
import anyio.to_thread

from wyckoff_cog.core.logging import get_logger
from wyckoff_cog.market_data.normalizer import normalize_ohlcv_rows
from wyckoff_cog.market_data.validator import DataValidator, ValidationReport

if TYPE_CHECKING:
    from collections.abc import Sequence
    from datetime import datetime

    from wyckoff_cog.core.types import Symbol, Timeframe
    from wyckoff_cog.market_data.models import OHLCVBar, ValidatedOHLCV


class CCXTLikeClient(Protocol):
    """Minimal protocol mirroring the slice of CCXT we actually use.

    Lets us inject a fake in tests without depending on the CCXT package.
    """

    def fetch_ohlcv(
        self,
        symbol: str,
        timeframe: str,
        since: int | None = ...,
        limit: int | None = ...,
        params: dict[str, Any] | None = ...,
    ) -> Sequence[Sequence[float | int]]: ...


class HistoricalDataFetcher:
    """Fetches historical OHLCV data, normalizes, and validates it."""

    def __init__(
        self,
        client: CCXTLikeClient,
        *,
        validator: DataValidator | None = None,
        request_delay_seconds: float = 0.25,
    ) -> None:
        self._client = client
        self._validator = validator if validator is not None else DataValidator()
        self._delay = request_delay_seconds
        self._log = get_logger("market_data.historical")

    async def fetch(
        self,
        *,
        symbol: Symbol,
        timeframe: Timeframe,
        since: datetime | None = None,
        limit: int = 500,
    ) -> tuple[ValidatedOHLCV | None, ValidationReport]:
        """Fetch a single page of OHLCV and return (validated_batch, report)."""
        if limit <= 0:
            raise ValueError("limit must be > 0")

        since_ms = int(since.timestamp() * 1000) if since is not None else None
        pair = symbol.pair
        self._log.info(
            "fetch_started",
            symbol=str(symbol),
            timeframe=timeframe.value,
            since=since.isoformat() if since else None,
            limit=limit,
        )
        rows = await anyio.to_thread.run_sync(
            lambda: self._client.fetch_ohlcv(pair, timeframe.value, since=since_ms, limit=limit)
        )
        bars: list[OHLCVBar] = normalize_ohlcv_rows(rows, symbol=symbol, timeframe=timeframe)
        self._log.info("fetch_normalized", bars=len(bars))
        validated, report = self._validator.validate(bars, symbol=symbol, timeframe=timeframe)
        if not report.is_clean:
            self._log.warning(
                "fetch_validation_issues",
                duplicates=report.duplicates_removed,
                gaps=len(report.gaps),
                outliers=len(report.outliers),
                invalid=report.invalid_count,
            )
        # Polite delay so we don't hammer the exchange when called in a loop.
        if self._delay > 0:
            await anyio.sleep(self._delay)
        return validated, report
