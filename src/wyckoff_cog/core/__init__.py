"""Core infrastructure shared across all cognitive layers.

This package contains:
- `types`     : Common value types (Symbol, Timeframe, identifiers).
- `clock`     : Clock abstraction (RealClock + ReplayClock) for deterministic time.
- `logging`   : Structured logging configuration.
- `validation`: Pydantic base classes for immutable, validated models.
- `events`    : Base Event protocol + EventEnvelope (typed, immutable).
- `event_bus` : Async pub/sub bus connecting cognitive layers.
- `replay`    : Event log + deterministic replay engine.
"""

from wyckoff_cog.core.clock import Clock, RealClock, ReplayClock
from wyckoff_cog.core.event_bus import EventBus, EventHandler
from wyckoff_cog.core.events import DomainEvent, EventEnvelope
from wyckoff_cog.core.logging import configure_logging, get_logger
from wyckoff_cog.core.replay import EventLog, InMemoryEventLog, ReplayEngine
from wyckoff_cog.core.types import Symbol, Timeframe
from wyckoff_cog.core.validation import ImmutableModel

__all__ = [
    "Clock",
    "DomainEvent",
    "EventBus",
    "EventEnvelope",
    "EventHandler",
    "EventLog",
    "ImmutableModel",
    "InMemoryEventLog",
    "RealClock",
    "ReplayClock",
    "ReplayEngine",
    "Symbol",
    "Timeframe",
    "configure_logging",
    "get_logger",
]
