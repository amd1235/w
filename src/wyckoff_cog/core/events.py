"""Base event types and the typed event envelope.

Every event flowing through the system is wrapped in an `EventEnvelope` that
carries metadata (timestamp, correlation id, source layer, schema version) and
the typed `DomainEvent` payload.

Events are immutable. Layers communicate exclusively through events — they do
not call each other's code directly.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import ClassVar, TypeVar

from pydantic import Field, field_validator

from wyckoff_cog.core.validation import ImmutableModel


class DomainEvent(ImmutableModel):
    """Base class for all domain events.

    Subclasses MUST set the class attribute `event_type` to a unique string.
    The `schema_version` allows backward-compatible event evolution.
    """

    event_type: ClassVar[str] = "domain.event"
    schema_version: ClassVar[int] = 1


T = TypeVar("T", bound=DomainEvent)


class EventEnvelope[T: DomainEvent](ImmutableModel):
    """Immutable wrapper carrying an event plus its metadata.

    The envelope is what travels across the event bus, the replay log, and any
    inter-layer boundary. Handlers receive the envelope and can inspect both
    the payload and the metadata.
    """

    event_id: uuid.UUID = Field(default_factory=uuid.uuid4)
    correlation_id: uuid.UUID | None = None
    causation_id: uuid.UUID | None = None
    occurred_at: datetime
    recorded_at: datetime
    source: str = Field(min_length=1, max_length=64)
    payload: T

    @field_validator("occurred_at", "recorded_at")
    @classmethod
    def _require_tzaware(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            raise ValueError("EventEnvelope timestamps must be timezone-aware")
        return value
