"""Clock abstraction for deterministic, replayable time handling.

Critical rule: production code MUST read time from a `Clock` instance,
never from `datetime.now()` directly. This is what makes replay deterministic.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import UTC, datetime, timedelta
from typing import Final


class Clock(ABC):
    """Abstract clock interface.

    Implementations:
    - `RealClock`: reads system time. Use in production / live mode.
    - `ReplayClock`: monotonically advances based on explicit `advance()` calls.
                     Use in replay / tests for fully deterministic time.
    """

    @abstractmethod
    def now(self) -> datetime:
        """Return the current time as a timezone-aware UTC datetime."""


class RealClock(Clock):
    """Real-time clock backed by the system clock."""

    def now(self) -> datetime:
        return datetime.now(UTC)


class ReplayClock(Clock):
    """Deterministic clock for replay and testing.

    The clock starts at `start` and only advances via `advance()` or `set_time()`.
    Time is monotonic — attempting to move backward raises ValueError.
    """

    _MIN_TIME: Final[datetime] = datetime(1970, 1, 1, tzinfo=UTC)

    def __init__(self, start: datetime) -> None:
        if start.tzinfo is None:
            raise ValueError("ReplayClock start time must be timezone-aware")
        self._current: datetime = start.astimezone(UTC)

    def now(self) -> datetime:
        return self._current

    def advance(self, delta: timedelta) -> datetime:
        """Advance the clock by `delta`. Returns the new current time.

        Raises ValueError if `delta` is negative.
        """
        if delta < timedelta(0):
            raise ValueError("Cannot advance clock by a negative delta")
        self._current = self._current + delta
        return self._current

    def set_time(self, time: datetime) -> datetime:
        """Jump the clock to `time` (must be >= current). Returns the new time.

        Raises ValueError if `time` is earlier than current time or naive.
        """
        if time.tzinfo is None:
            raise ValueError("set_time requires a timezone-aware datetime")
        new_time = time.astimezone(UTC)
        if new_time < self._current:
            raise ValueError(
                f"ReplayClock is monotonic: cannot move from {self._current} to {new_time}"
            )
        self._current = new_time
        return self._current
