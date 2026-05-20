from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from wyckoff_cog.core.clock import RealClock, ReplayClock


class TestRealClock:
    def test_now_returns_tzaware_utc(self) -> None:
        clock = RealClock()
        now = clock.now()
        assert now.tzinfo is not None
        assert now.utcoffset() == timedelta(0)


class TestReplayClock:
    def test_starts_at_given_time(self) -> None:
        start = datetime(2025, 1, 1, tzinfo=UTC)
        clock = ReplayClock(start=start)
        assert clock.now() == start

    def test_naive_datetime_rejected(self) -> None:
        with pytest.raises(ValueError, match="timezone-aware"):
            ReplayClock(start=datetime(2025, 1, 1))

    def test_advance_moves_forward(self) -> None:
        start = datetime(2025, 1, 1, tzinfo=UTC)
        clock = ReplayClock(start=start)
        new = clock.advance(timedelta(seconds=30))
        assert new == start + timedelta(seconds=30)
        assert clock.now() == new

    def test_advance_rejects_negative(self) -> None:
        clock = ReplayClock(start=datetime(2025, 1, 1, tzinfo=UTC))
        with pytest.raises(ValueError, match="negative"):
            clock.advance(timedelta(seconds=-1))

    def test_set_time_moves_to_future(self) -> None:
        start = datetime(2025, 1, 1, tzinfo=UTC)
        target = datetime(2025, 1, 2, tzinfo=UTC)
        clock = ReplayClock(start=start)
        clock.set_time(target)
        assert clock.now() == target

    def test_set_time_rejects_backward_move(self) -> None:
        clock = ReplayClock(start=datetime(2025, 1, 2, tzinfo=UTC))
        with pytest.raises(ValueError, match="monotonic"):
            clock.set_time(datetime(2025, 1, 1, tzinfo=UTC))

    def test_set_time_rejects_naive(self) -> None:
        clock = ReplayClock(start=datetime(2025, 1, 1, tzinfo=UTC))
        with pytest.raises(ValueError, match="timezone-aware"):
            clock.set_time(datetime(2025, 6, 1))
