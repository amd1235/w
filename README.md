# Wyckoff Cognitive Financial Operating System

> Cognitive Market Interpretation System — deterministic, replayable, explainable.

## Vision

نظام تفسير سلوك السوق (Market Interpretation System) — مش نظام تنبؤ أو إشارات تداول.

**القاعدة الذهبية:** Deterministic Cognition First. كل طبقة تشتغل وتتختبر deterministically قبل ما نضيف أي AI.

## الحالة الحالية

المشروع في مرحلة **Phase 0 (Foundation) + Phase 1 (Market Data)** — لسه في طور البناء. شوف [PHASES.md](./docs/PHASES.md) لخطة المراحل الكاملة.

## Project Structure

```
src/wyckoff_cog/
├── core/              # Clock, EventBus, Logging, Validation, Replay
├── market_data/       # OHLCV models, historical fetcher, normalizer, validator
├── perception/        # (Phase 2 — skeleton فقط حالياً)
├── formalization/     # (Phase 3)
├── primitives/        # (Phase 4)
├── events/            # (Phase 5)
├── context/           # (Phase 6)
├── narrative/         # (Phase 7)
├── explainability/    # (Phase 8)
├── replay/            # (Phase 9)
└── config.py
tests/
├── architecture/      # Architecture enforcement tests (import-linter)
├── unit/              # Unit + property-based tests
└── integration/
```

## Quick Start

المشروع بيستخدم [uv](https://github.com/astral-sh/uv) لإدارة الـ environment.

```bash
# Install dependencies
uv sync --all-extras

# Run tests
uv run pytest

# Lint & type-check
uv run ruff check .
uv run ruff format --check .
uv run mypy src/

# Architecture enforcement
uv run lint-imports
```

## Architectural Principles

- **Immutable state** — كل event/object frozen Pydantic model.
- **Typed contracts** — strict typing مع mypy في كل الـ public APIs.
- **Event-driven** — الطبقات تتواصل عبر `EventBus` بس، مفيش direct imports بين الـ layers.
- **Replayable** — كل cognition تقدر تتنفذ deterministically من event log.
- **Clock-abstracted** — مفيش `datetime.now()`. كل حاجة بتقرأ من `Clock` interface.
- **Architecture enforced** — `import-linter` بيمنع coupling بين الـ layers في الـ CI.

## License

MIT (placeholder — set as appropriate)
