"""Event log + deterministic replay engine.

The `EventLog` records every envelope published. The `ReplayEngine` reads from
an `EventLog` and re-publishes envelopes through a fresh `EventBus`, advancing
a `ReplayClock` so handlers observe time exactly as it occurred originally.

This is the foundation of the system's "replay-first" property: any session
can be re-executed deterministically from its event log.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

from wyckoff_cog.core.logging import get_logger

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Iterable

    from wyckoff_cog.core.clock import ReplayClock
    from wyckoff_cog.core.event_bus import EventBus
    from wyckoff_cog.core.events import DomainEvent, EventEnvelope


class EventLog(ABC):
    """Append-only log of envelopes, replayable in order."""

    @abstractmethod
    async def append(self, envelope: EventEnvelope[DomainEvent]) -> None:
        """Append a single envelope to the log."""

    @abstractmethod
    def stream(self) -> AsyncIterator[EventEnvelope[DomainEvent]]:
        """Yield envelopes in append order. Concrete impls are async generators."""

    @abstractmethod
    def __len__(self) -> int:
        """Number of envelopes in the log."""


class InMemoryEventLog(EventLog):
    """Simple in-memory event log. Suitable for tests and small replays."""

    def __init__(self, initial: Iterable[EventEnvelope[DomainEvent]] = ()) -> None:
        self._items: list[EventEnvelope[DomainEvent]] = list(initial)

    async def append(self, envelope: EventEnvelope[DomainEvent]) -> None:
        self._items.append(envelope)

    async def stream(self) -> AsyncIterator[EventEnvelope[DomainEvent]]:
        for item in self._items:
            yield item

    def __len__(self) -> int:
        return len(self._items)

    def snapshot(self) -> tuple[EventEnvelope[DomainEvent], ...]:
        """Return an immutable snapshot of the current log contents (for tests)."""
        return tuple(self._items)


class ReplayEngine:
    """Replays envelopes from an `EventLog` through a fresh `EventBus`.

    The engine drives a `ReplayClock` forward to each envelope's `occurred_at`
    timestamp before dispatching, so handlers see the same wall-clock time as
    they did originally.

    Determinism guarantees:
    - Envelopes are dispatched in the order they appear in the log.
    - The clock advances monotonically (never backward).
    - Each subscriber receives the same envelopes in the same order as the
      original run, assuming subscriptions are registered in the same order.
    """

    def __init__(self, *, bus: EventBus[DomainEvent], clock: ReplayClock) -> None:
        self._bus = bus
        self._clock = clock
        self._log = get_logger("core.replay")

    async def run(self, source: EventLog) -> int:
        """Replay all envelopes from `source`. Returns the count dispatched."""
        count = 0
        async for envelope in source.stream():
            if envelope.occurred_at >= self._clock.now():
                self._clock.set_time(envelope.occurred_at)
            await self._bus.replay(envelope)
            count += 1
        self._log.info("replay_complete", count=count)
        return count
