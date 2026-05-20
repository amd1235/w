from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import ClassVar

import pytest
from pydantic import ValidationError

from wyckoff_cog.core.events import DomainEvent, EventEnvelope


class _Ping(DomainEvent):
    event_type: ClassVar[str] = "test.ping"
    payload: str


class TestEventEnvelope:
    def test_construction(self) -> None:
        now = datetime.now(UTC)
        env = EventEnvelope[_Ping](
            occurred_at=now,
            recorded_at=now,
            source="test",
            payload=_Ping(payload="hi"),
        )
        assert env.payload.payload == "hi"
        assert isinstance(env.event_id, uuid.UUID)

    def test_naive_timestamp_rejected(self) -> None:
        naive = datetime(2025, 1, 1)
        aware = datetime(2025, 1, 1, tzinfo=UTC)
        with pytest.raises(ValidationError, match="timezone-aware"):
            EventEnvelope[_Ping](
                occurred_at=naive,
                recorded_at=aware,
                source="test",
                payload=_Ping(payload="x"),
            )

    def test_envelope_is_frozen(self) -> None:
        now = datetime.now(UTC)
        env = EventEnvelope[_Ping](
            occurred_at=now,
            recorded_at=now,
            source="test",
            payload=_Ping(payload="hi"),
        )
        with pytest.raises(ValidationError):
            env.source = "other"  # type: ignore[misc]
