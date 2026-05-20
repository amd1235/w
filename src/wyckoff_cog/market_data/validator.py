"""Data integrity validation.

Responsibilities:
- Detect & remove duplicate bars (same open_time).
- Detect gaps (missing intervals).
- Flag schema/temporal inconsistencies.
- Produce either a `ValidatedOHLCV` or a structured error report.

This layer NEVER fabricates data: gaps are reported, never silently
interpolated. Outliers are flagged, never modified.
"""

from __future__ import annotations

import itertools
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Final

from pydantic import Field

from wyckoff_cog.core.logging import get_logger
from wyckoff_cog.core.types import Symbol, Timeframe
from wyckoff_cog.core.validation import ImmutableModel
from wyckoff_cog.market_data.models import OHLCVBar, ValidatedOHLCV

if TYPE_CHECKING:
    from collections.abc import Iterable


class DataIntegrityError(ValueError):
    """Raised when data violates invariants that cannot be auto-recovered."""


class Gap(ImmutableModel):
    """A missing interval between two consecutive bars."""

    after_time: datetime
    before_time: datetime
    missing_bars: int = Field(gt=0)


class Outlier(ImmutableModel):
    """A bar flagged as anomalous (NOT removed — just flagged for inspection)."""

    open_time: datetime
    reason: str = Field(min_length=1, max_length=120)
    z_score: float | None = None


class ValidationReport(ImmutableModel):
    """Structured report produced by `DataValidator.validate`."""

    symbol: Symbol
    timeframe: Timeframe
    input_count: int = Field(ge=0)
    accepted_count: int = Field(ge=0)
    duplicates_removed: int = Field(ge=0)
    gaps: tuple[Gap, ...] = Field(default_factory=tuple)
    outliers: tuple[Outlier, ...] = Field(default_factory=tuple)
    invalid_count: int = Field(ge=0)

    @property
    def is_clean(self) -> bool:
        """True if there were no duplicates, gaps, outliers, or rejects."""
        return (
            self.duplicates_removed == 0
            and not self.gaps
            and not self.outliers
            and self.invalid_count == 0
        )


_DEFAULT_OUTLIER_Z: Final[float] = 8.0


class DataValidator:
    """Deterministic validator: same input → same output report and dataset.

    Note: gaps are never filled. The caller decides whether to accept a
    contiguous run, split into multiple `ValidatedOHLCV` instances, or fetch
    the missing intervals separately.
    """

    def __init__(self, *, outlier_z_threshold: float = _DEFAULT_OUTLIER_Z) -> None:
        if outlier_z_threshold <= 0:
            raise ValueError("outlier_z_threshold must be > 0")
        self._outlier_z = outlier_z_threshold
        self._log = get_logger("market_data.validator")

    def validate(
        self,
        bars: Iterable[OHLCVBar],
        *,
        symbol: Symbol,
        timeframe: Timeframe,
    ) -> tuple[ValidatedOHLCV | None, ValidationReport]:
        """Validate `bars` and return (validated_batch, report).

        The validated batch is None if no contiguous run survived.
        """
        input_list = list(bars)
        input_count = len(input_list)

        # 1. Schema / symbol / timeframe filter
        kept: list[OHLCVBar] = []
        invalid_count = 0
        for bar in input_list:
            if bar.symbol != symbol or bar.timeframe != timeframe:
                invalid_count += 1
                continue
            kept.append(bar)

        # 2. Sort by time + dedupe (keep first occurrence)
        kept.sort(key=lambda b: b.open_time)
        deduped: list[OHLCVBar] = []
        seen: set[datetime] = set()
        duplicates = 0
        for bar in kept:
            if bar.open_time in seen:
                duplicates += 1
                continue
            seen.add(bar.open_time)
            deduped.append(bar)

        # 3. Detect gaps (without filling them)
        gaps = self._detect_gaps(deduped, timeframe)

        # 4. Find the longest contiguous run (no gaps)
        contiguous_run = self._longest_contiguous_run(deduped, timeframe)

        # 5. Outlier detection on the contiguous run
        outliers = self._detect_outliers(contiguous_run)

        validated: ValidatedOHLCV | None = None
        if contiguous_run:
            validated = ValidatedOHLCV(bars=tuple(contiguous_run))

        report = ValidationReport(
            symbol=symbol,
            timeframe=timeframe,
            input_count=input_count,
            accepted_count=len(contiguous_run),
            duplicates_removed=duplicates,
            gaps=tuple(gaps),
            outliers=tuple(outliers),
            invalid_count=invalid_count,
        )
        self._log.info(
            "validation_complete",
            symbol=str(symbol),
            timeframe=timeframe.value,
            input=input_count,
            accepted=report.accepted_count,
            duplicates=duplicates,
            gaps=len(gaps),
            outliers=len(outliers),
            invalid=invalid_count,
        )
        return validated, report

    @staticmethod
    def _detect_gaps(bars: list[OHLCVBar], timeframe: Timeframe) -> list[Gap]:
        expected_delta = timeframe.seconds
        gaps: list[Gap] = []
        for prev, curr in itertools.pairwise(bars):
            delta = int((curr.open_time - prev.open_time).total_seconds())
            if delta == expected_delta:
                continue
            if delta < expected_delta:
                # Overlap/non-monotonic — shouldn't happen after dedupe but defend.
                continue
            missing = (delta // expected_delta) - 1
            if missing > 0:
                gaps.append(
                    Gap(
                        after_time=prev.open_time,
                        before_time=curr.open_time,
                        missing_bars=missing,
                    )
                )
        return gaps

    @staticmethod
    def _longest_contiguous_run(bars: list[OHLCVBar], timeframe: Timeframe) -> list[OHLCVBar]:
        if not bars:
            return []
        expected_delta = timeframe.seconds
        best: list[OHLCVBar] = []
        current: list[OHLCVBar] = [bars[0]]
        for prev, curr in itertools.pairwise(bars):
            delta = int((curr.open_time - prev.open_time).total_seconds())
            if delta == expected_delta:
                current.append(curr)
            else:
                if len(current) > len(best):
                    best = current
                current = [curr]
        if len(current) > len(best):
            best = current
        return best

    def _detect_outliers(self, bars: list[OHLCVBar]) -> list[Outlier]:
        if len(bars) < 10:
            return []
        ranges = [float(b.range) for b in bars]
        n = len(ranges)
        mean = sum(ranges) / n
        variance = sum((r - mean) ** 2 for r in ranges) / n
        std = variance**0.5
        if std == 0:
            return []
        outliers: list[Outlier] = []
        for bar, r in zip(bars, ranges, strict=True):
            z = (r - mean) / std
            if abs(z) >= self._outlier_z:
                outliers.append(
                    Outlier(
                        open_time=bar.open_time,
                        reason="range_z_score",
                        z_score=z,
                    )
                )
        return outliers


__all__ = [
    "DataIntegrityError",
    "DataValidator",
    "Gap",
    "Outlier",
    "ValidationReport",
]


# Suppress unused-import warning for Decimal (kept for typing clarity in future).
_ = Decimal
