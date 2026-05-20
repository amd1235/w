"""Typed async event bus connecting cognitive layers.

Layers publish typed events; subscribers register handlers per event type.
Handlers are awaited sequentially per event (deterministic ordering) but
different events can be processed concurrently if you call `publish` from
multiple tasks.

Key properties:
- Strongly typed: subscribers receive the exact `EventEnvelope[T]` they signed up for.
- Immutable events: handlers cannot mutate the payload (Pydantic frozen models).
- Replayable: pair with `EventLog` to record every published envelope.
- No silent failures: handler exceptions are propagated to a dead-letter handler
  if one is registered, otherwise re-raised.

Architectural rule: layers MUST NOT import each other directly. They communicate
through the bus only.
"""

from __future__ import annotations

import inspect
import uuid
from collections import defaultdict
from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING, TypeVar, cast

from wyckoff_cog.core.events import DomainEvent, EventEnvelope
from wyckoff_cog.core.logging import get_logger

if TYPE_CHECKING:
    from datetime import datetime

    from wyckoff_cog.core.clock import Clock


T = TypeVar("T", bound=DomainEvent)


EventHandler = Callable[[EventEnvelope[T]], Awaitable[None]]
"""Async function that handles a typed envelope."""

DeadLetterHandler = Callable[[EventEnvelope[DomainEvent], BaseException], Awaitable[None]]
"""Async function invoked when a handler raises."""


class EventBus[T: DomainEvent]:
    """Async pub/sub bus with typed subscriptions.

    The bus is NOT thread-safe — use a single bus per event loop. For
    deterministic replay, use the same `Clock` instance for both the bus and
    the replay engine.
    """

    def __init__(
        self,
        *,
        clock: Clock,
        source: str = "event_bus",
        dead_letter: DeadLetterHandler | None = None,
    ) -> None:
        self._clock = clock
        self._source = source
        self._dead_letter = dead_letter
        self._handlers: dict[type[DomainEvent], list[EventHandler[DomainEvent]]] = defaultdict(list)
        self._log = get_logger("core.event_bus", source=source)

    def subscribe(
        self,
        event_type: type[T],
        handler: EventHandler[T],
    ) -> Callable[[], None]:
        """Register `handler` for events of `event_type`.

        Returns an `unsubscribe` callable.
        """
        if not inspect.iscoroutinefunction(handler):
            raise TypeError(f"EventBus handlers must be async functions; got {handler!r}")
        bucket = self._handlers[event_type]
        erased_handler = cast("EventHandler[DomainEvent]", handler)
        bucket.append(erased_handler)
        self._log.debug("subscribed", event_type=event_type.__name__)

        def unsubscribe() -> None:
            if erased_handler in bucket:
                bucket.remove(erased_handler)
                self._log.debug("unsubscribed", event_type=event_type.__name__)

        return unsubscribe

    async def publish(
        self,
        payload: T,
        *,
        occurred_at: datetime | None = None,
        correlation_id: uuid.UUID | None = None,
        causation_id: uuid.UUID | None = None,
        source: str | None = None,
    ) -> EventEnvelope[T]:
        """Wrap `payload` in an envelope and dispatch to all subscribers.

        Subscribers registered for the exact type AND for any superclass in the
        event's MRO (up to and including `DomainEvent`) are notified, in
        registration order.

        Returns the envelope that was dispatched.
        """
        now = self._clock.now()
        envelope: EventEnvelope[T] = EventEnvelope(
            event_id=uuid.uuid4(),
            correlation_id=correlation_id,
            causation_id=causation_id,
            occurred_at=occurred_at if occurred_at is not None else now,
            recorded_at=now,
            source=source if source is not None else self._source,
            payload=payload,
        )
        await self._dispatch(cast("EventEnvelope[DomainEvent]", envelope))
        return envelope

    async def replay(self, envelope: EventEnvelope[T]) -> None:
        """Re-dispatch a previously recorded envelope (no new metadata)."""
        await self._dispatch(cast("EventEnvelope[DomainEvent]", envelope))

    async def _dispatch(self, envelope: EventEnvelope[DomainEvent]) -> None:
        payload_type = type(envelope.payload)
        self._log.debug(
            "publish",
            event_id=str(envelope.event_id),
            event_type=payload_type.__name__,
        )

        # Iterate the MRO so handlers on base classes also receive the event.
        seen: set[int] = set()
        for cls in payload_type.__mro__:
            if not issubclass(cls, DomainEvent):
                continue
            for handler in self._handlers.get(cls, ()):
                if id(handler) in seen:
                    continue
                seen.add(id(handler))
                await self._invoke(handler, envelope)

    async def _invoke(
        self,
        handler: EventHandler[DomainEvent],
        envelope: EventEnvelope[DomainEvent],
    ) -> None:
        try:
            await handler(envelope)
        except BaseException as exc:
            self._log.error(
                "handler_failed",
                event_id=str(envelope.event_id),
                handler=getattr(handler, "__qualname__", repr(handler)),
                error=str(exc),
            )
            if self._dead_letter is not None:
                await self._dead_letter(envelope, exc)
            else:
                raise
