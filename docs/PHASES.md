# Phases Roadmap

This document is the canonical roadmap for the Wyckoff Cognitive Financial
Operating System. Phases are executed strictly in order, each phase produces
a stable, tested, deployable system before the next begins.

## Status

| Phase | Description | Status |
| --- | --- | --- |
| 0 | Engineering foundation (event bus, clock, logging, validation, replay) | ✓ in this PR |
| 1 | Market data layer (CCXT historical, normalize, validate) | ✓ partial in this PR |
| 2 | Perception engine | not started |
| 3 | Formalization layer | not started |
| 4 | Primitive engine | not started |
| 5 | Event engine | not started |
| 6 | Context engine | not started |
| 7 | Narrative engine | not started |
| 8 | Explainability layer | not started |
| 9 | Replay & simulation orchestration | partial — core building blocks exist |
| 10 | Live incremental cognition | not started |
| 11 | Advanced cognition (hypotheses, counter-hypotheses, uncertainty) | not started |
| 12 | AI interpretation layer | not started |
| 13 | Visualization | not started |
| 14 | Governance & stability | partial — `import-linter` + architecture tests |

## Cognitive pipeline

The deeper cognitive flow follows this strict layering. Each layer depends
only on the ones below it (enforced by `import-linter`).

```
market_data
    └─> perception
            └─> formalization
                    └─> primitives
                            └─> events
                                    └─> context
                                            └─> narrative
                                                    └─> explainability
```

`core` is shared infrastructure available to all layers; it must not depend on
any of them.

## Phase 0 acceptance checklist

- [x] Project structure with strict typing (`mypy --strict`)
- [x] Immutable Pydantic v2 base model (`ImmutableModel`)
- [x] `Clock` abstraction (`RealClock`, `ReplayClock`)
- [x] Structured logging (`structlog`, JSON output)
- [x] Typed `DomainEvent` + `EventEnvelope`
- [x] Async `EventBus` with subscriptions, dead-letter, replay support
- [x] `EventLog` + `ReplayEngine` with deterministic replay
- [x] Linting (`ruff`), formatting (`ruff format`), import-linter contracts
- [x] Pre-commit hooks
- [x] CI workflow on push/PR
- [x] Unit + architecture tests covering all of the above

## Phase 1 acceptance checklist

- [x] Immutable `OHLCVBar` + `ValidatedOHLCV` with strict validation
- [x] Canonical Symbol + Timeframe enum
- [x] CCXT-style row normalizer
- [x] Deterministic `DataValidator` (duplicates, gaps, outliers — gaps never filled)
- [x] `HistoricalDataFetcher` using a CCXT-like protocol
- [x] Unit tests with an in-memory fake CCXT client (no network required for CI)
- [ ] Live WebSocket realtime feed (deferred to a follow-up PR)
- [ ] Event-bus integration: publish `OHLCVBatchEvent` on fetch (deferred)

## Out of scope for this PR

- Realtime WebSocket connectivity (Binance native WS)
- Perception, formalization, primitives, events, context, narrative
- AI interpretation
- Visualization

These will land in dedicated, smaller PRs so the foundation can be validated
end-to-end first.
