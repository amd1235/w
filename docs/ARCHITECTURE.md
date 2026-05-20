# Architecture

## Principles

1. **Deterministic Cognition First.** All cognitive layers must be deterministic
   and replayable before any AI is introduced.
2. **Immutable state.** Every domain object is a frozen Pydantic v2 model.
3. **Typed contracts.** `mypy --strict` everywhere; no `Any` in public APIs.
4. **Event-driven.** Layers communicate by publishing typed events on a shared
   `EventBus`. No direct cross-layer imports.
5. **Replay-first.** Every cognition path is reproducible by re-publishing the
   recorded `EventLog` through a fresh `EventBus` driven by a `ReplayClock`.
6. **Architecture is enforced, not just documented.** `import-linter` contracts
   and architecture tests run in CI; a violation fails the build.
7. **No fabrication.** Data validation reports gaps and outliers but never
   silently interpolates or modifies values.

## Layering

```
core ◀── shared infrastructure (no upward deps)
   │
market_data ── perception ── formalization ── primitives ── events
                                      │
                                   context ── narrative ── explainability
```

Each cognitive layer can import only from layers strictly below it. The
`core` package is shared infrastructure and may be imported from anywhere.

## Core building blocks (Phase 0)

| Module | Responsibility |
| --- | --- |
| `core.clock` | `Clock` abstraction with `RealClock` and `ReplayClock`. Production code must never call `datetime.now()` directly. |
| `core.events` | `DomainEvent` base class + generic `EventEnvelope[T]` carrying metadata. |
| `core.event_bus` | Async, typed pub/sub bus with dead-letter routing. |
| `core.replay` | `EventLog` + `ReplayEngine` for deterministic replay. |
| `core.validation` | `ImmutableModel` — frozen, strict-extra Pydantic base. |
| `core.logging` | `structlog`-backed JSON structured logging. |
| `core.types` | `Symbol` + `Timeframe` value types. |

## Market data layer (Phase 1)

| Module | Responsibility |
| --- | --- |
| `market_data.models` | `OHLCVBar` and `ValidatedOHLCV` immutable models. |
| `market_data.normalizer` | Translates CCXT-style rows into canonical `OHLCVBar`. |
| `market_data.validator` | `DataValidator` that detects duplicates, gaps, outliers, and produces a structured report. |
| `market_data.historical` | `HistoricalDataFetcher` over a CCXT-like protocol. |
| `market_data.events` | `OHLCVBarEvent`, `OHLCVBatchEvent`. |

## Why not Pandas?

The blueprint originally listed Pandas. Pandas has two issues for this system:

1. **Async-unfriendly.** Pandas operations are CPU-bound and synchronous; they
   block the event loop unless offloaded to a thread pool.
2. **Type opacity.** Pandas columns are loosely typed at runtime, which works
   against the "strict contracts" rule.

We use [Polars](https://pola.rs) when batch numeric workloads land in
the perception / formalization layers (Phase 2+). For Phase 0/1 we stay with
plain `Decimal` and `tuple`-based domain objects.

## Why not SQLite for the event log?

Out of scope for Phase 0. The current `InMemoryEventLog` is enough for
tests and short replays. When durability is needed, we will add a
PostgreSQL+TimescaleDB-backed `EventLog` implementation behind the same
abstract interface — no other layer changes.

## Clock abstraction in practice

Every component that needs to know the time receives a `Clock` instance
through its constructor. In tests and replay, this is a `ReplayClock` that
the test or replay engine drives forward explicitly. In production, it is a
`RealClock`. There is **no** call to `datetime.now()` in production code.

## Determinism guarantees

- **Pure functions** wherever possible (`normalize_ohlcv_row`,
  `DataValidator.validate`).
- **Decimal** for money/price arithmetic; no floats in the canonical schema.
- **Monotonic ReplayClock**: time can only move forward.
- **EventBus dispatch order**: handlers receive events in the order they
  subscribed, and events are dispatched in publish order.
- **`hypothesis` property-based tests** (added in Phase 2) will fuzz invariants
  that the unit tests can only assert by example.
