from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import ClassVar

import pytest

from wyckoff_cog.core.clock import ReplayClock
from wyckoff_cog.core.event_bus import EventBus
from wyckoff_cog.core.events import DomainEvent, EventEnvelope
from wyckoff_cog.core.replay import InMemoryEventLog, ReplayEngine


class _Tick(DomainEvent):
    event_type: ClassVar[str] = "test.tick"
    value: int


@pytest.fixture
def start() -> datetime:
    return datetime(2025, 1, 1, tzinfo=UTC)


class TestInMemoryEventLog:
    async def test_append_and_stream(self, start: datetime) -> None:
        log: InMemoryEventLog = InMemoryEventLog()
        envelopes = [
            EventEnvelope[_Tick](
                occurred_at=start + timedelta(seconds=i),
                recorded_at=start + timedelta(seconds=i),
                source="t",
                payload=_Tick(value=i),
            )
            for i in range(3)
        ]
        for env in envelopes:
            await log.append(env)
        assert len(log) == 3
        collected = [env async for env in log.stream()]
        assert collected == envelopes


class TestReplayEngine:
    async def test_replay_dispatches_in_order_and_advances_clock(self, start: datetime) -> None:
        # Phase 1: record events on a "live" bus + log.
        live_clock = ReplayClock(start=start)
        live_bus: EventBus[DomainEvent] = EventBus(clock=live_clock, source="live")
        log: InMemoryEventLog = InMemoryEventLog()

        async def recorder(env: EventEnvelope[DomainEvent]) -> None:
            await log.append(env)

        live_bus.subscribe(_Tick, recorder)

        for i in range(5):
            live_clock.advance(timedelta(seconds=1))
            await live_bus.publish(_Tick(value=i))

        assert len(log) == 5

        # Phase 2: replay through a fresh bus with a fresh ReplayClock.
        replay_clock = ReplayClock(start=start)
        replay_bus: EventBus[DomainEvent] = EventBus(clock=replay_clock, source="replay")
        observed_values: list[int] = []
        observed_times: list[datetime] = []

        async def observer(env: EventEnvelope[_Tick]) -> None:
            observed_values.append(env.payload.value)
            observed_times.append(replay_clock.now())

        replay_bus.subscribe(_Tick, observer)

        engine = ReplayEngine(bus=replay_bus, clock=replay_clock)
        count = await engine.run(log)

        assert count == 5
        assert observed_values == [0, 1, 2, 3, 4]
        # Replay clock advanced to each event's occurred_at before dispatching.
        assert all(observed_times[i] == start + timedelta(seconds=i + 1) for i in range(5))

    async def test_replay_is_deterministic(self, start: datetime) -> None:
        """Running the same log twice produces identical observations."""

        def build_log() -> InMemoryEventLog:
            log: InMemoryEventLog = InMemoryEventLog()
            for i in range(10):
                env = EventEnvelope[_Tick](
                    occurred_at=start + timedelta(seconds=i),
                    recorded_at=start + timedelta(seconds=i),
                    source="t",
                    payload=_Tick(value=i),
                )
                log._items.append(env)
            return log

        async def replay_once() -> list[int]:
            clock = ReplayClock(start=start)
            bus: EventBus[DomainEvent] = EventBus(clock=clock, source="r")
            collected: list[int] = []

            async def obs(env: EventEnvelope[_Tick]) -> None:
                collected.append(env.payload.value)

            bus.subscribe(_Tick, obs)
            engine = ReplayEngine(bus=bus, clock=clock)
            await engine.run(build_log())
            return collected

        a = await replay_once()
        b = await replay_once()
        assert a == b
