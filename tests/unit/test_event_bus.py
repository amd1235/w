from __future__ import annotations

from datetime import UTC, datetime
from typing import ClassVar

import pytest

from wyckoff_cog.core.clock import ReplayClock
from wyckoff_cog.core.event_bus import EventBus
from wyckoff_cog.core.events import DomainEvent, EventEnvelope


class _Ping(DomainEvent):
    event_type: ClassVar[str] = "test.ping"
    text: str


class _Pong(DomainEvent):
    event_type: ClassVar[str] = "test.pong"
    text: str


class _SpecialPing(_Ping):
    event_type: ClassVar[str] = "test.special_ping"


@pytest.fixture
def clock() -> ReplayClock:
    return ReplayClock(start=datetime(2025, 1, 1, tzinfo=UTC))


@pytest.fixture
def bus(clock: ReplayClock) -> EventBus[DomainEvent]:
    return EventBus(clock=clock, source="test")


class TestEventBus:
    async def test_handler_receives_event(self, bus: EventBus[DomainEvent]) -> None:
        received: list[EventEnvelope[_Ping]] = []

        async def handler(env: EventEnvelope[_Ping]) -> None:
            received.append(env)

        bus.subscribe(_Ping, handler)
        await bus.publish(_Ping(text="hello"))
        assert len(received) == 1
        assert received[0].payload.text == "hello"

    async def test_handler_not_called_for_other_types(self, bus: EventBus[DomainEvent]) -> None:
        received: list[EventEnvelope[_Ping]] = []

        async def handler(env: EventEnvelope[_Ping]) -> None:
            received.append(env)

        bus.subscribe(_Ping, handler)
        await bus.publish(_Pong(text="hi"))
        assert received == []

    async def test_subclass_event_received_by_parent_handler(
        self, bus: EventBus[DomainEvent]
    ) -> None:
        received: list[EventEnvelope[_Ping]] = []

        async def handler(env: EventEnvelope[_Ping]) -> None:
            received.append(env)

        bus.subscribe(_Ping, handler)
        await bus.publish(_SpecialPing(text="sub"))
        assert len(received) == 1
        assert received[0].payload.text == "sub"

    async def test_multiple_handlers_called_in_order(self, bus: EventBus[DomainEvent]) -> None:
        order: list[str] = []

        async def h1(env: EventEnvelope[_Ping]) -> None:
            order.append("h1")

        async def h2(env: EventEnvelope[_Ping]) -> None:
            order.append("h2")

        bus.subscribe(_Ping, h1)
        bus.subscribe(_Ping, h2)
        await bus.publish(_Ping(text="x"))
        assert order == ["h1", "h2"]

    async def test_unsubscribe_stops_handler(self, bus: EventBus[DomainEvent]) -> None:
        received: list[EventEnvelope[_Ping]] = []

        async def handler(env: EventEnvelope[_Ping]) -> None:
            received.append(env)

        unsub = bus.subscribe(_Ping, handler)
        await bus.publish(_Ping(text="a"))
        unsub()
        await bus.publish(_Ping(text="b"))
        assert len(received) == 1
        assert received[0].payload.text == "a"

    async def test_sync_handler_rejected(self, bus: EventBus[DomainEvent]) -> None:
        def sync_handler(env: EventEnvelope[_Ping]) -> None:
            return None

        with pytest.raises(TypeError, match="async"):
            bus.subscribe(_Ping, sync_handler)  # type: ignore[arg-type]

    async def test_handler_exception_propagates_without_dead_letter(
        self, bus: EventBus[DomainEvent]
    ) -> None:
        async def boom(env: EventEnvelope[_Ping]) -> None:
            raise RuntimeError("boom")

        bus.subscribe(_Ping, boom)
        with pytest.raises(RuntimeError, match="boom"):
            await bus.publish(_Ping(text="x"))

    async def test_handler_exception_routed_to_dead_letter(self, clock: ReplayClock) -> None:
        captured: list[tuple[EventEnvelope[DomainEvent], BaseException]] = []

        async def dl(env: EventEnvelope[DomainEvent], exc: BaseException) -> None:
            captured.append((env, exc))

        async def boom(env: EventEnvelope[_Ping]) -> None:
            raise RuntimeError("kaboom")

        local_bus = EventBus(clock=clock, source="test", dead_letter=dl)
        local_bus.subscribe(_Ping, boom)
        await local_bus.publish(_Ping(text="x"))
        assert len(captured) == 1
        assert isinstance(captured[0][1], RuntimeError)

    async def test_published_envelope_uses_clock(
        self, bus: EventBus[DomainEvent], clock: ReplayClock
    ) -> None:
        env = await bus.publish(_Ping(text="x"))
        assert env.recorded_at == clock.now()
        assert env.occurred_at == clock.now()
