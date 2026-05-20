"""Structured logging configuration using structlog.

All logs are JSON-formatted, include correlation IDs, and integrate with the
event bus for trace correlation across cognitive layers.
"""

from __future__ import annotations

import logging
import sys
from typing import Any

import structlog


def configure_logging(
    *,
    level: str = "INFO",
    json_format: bool = True,
) -> None:
    """Configure global structlog + stdlib logging.

    Call once at process startup.

    Args:
        level: Minimum log level (e.g. "DEBUG", "INFO", "WARNING").
        json_format: If True, emit JSON. If False, use a colored console renderer
                     (useful during development).
    """
    numeric_level = logging.getLevelName(level.upper())
    if not isinstance(numeric_level, int):
        raise ValueError(f"Invalid log level: {level}")

    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=numeric_level,
        force=True,
    )

    processors: list[structlog.types.Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
    ]

    if json_format:
        processors.append(structlog.processors.JSONRenderer())
    else:
        processors.append(structlog.dev.ConsoleRenderer(colors=True))

    structlog.configure(
        processors=processors,
        wrapper_class=structlog.make_filtering_bound_logger(numeric_level),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str, **initial_values: Any) -> Any:
    """Get a structlog logger bound with `name` and optional initial context.

    Returns `Any` rather than a concrete type because structlog's runtime
    type depends on the configured wrapper class (filtering bound logger).

    Example:
        log = get_logger("market_data.historical", exchange="binance")
        log.info("fetch_started", symbol="BTC/USDT")
    """
    logger = structlog.get_logger(name)
    if initial_values:
        logger = logger.bind(**initial_values)
    return logger
