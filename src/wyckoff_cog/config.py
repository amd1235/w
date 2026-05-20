"""Application configuration using pydantic-settings.

Settings are loaded from environment variables; secrets must be passed in
externally and never hardcoded. The configuration is immutable once loaded.
"""

from __future__ import annotations

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class AppSettings(BaseSettings):
    """Application-wide configuration."""

    model_config = SettingsConfigDict(
        env_prefix="WYCKOFF_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        frozen=True,
    )

    log_level: str = Field(default="INFO")
    log_json: bool = Field(default=True)
    default_exchange: str = Field(default="binance")
