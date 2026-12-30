"""Application configuration powered by Pydantic Settings."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Centralized runtime settings loaded from environment variables or `.env`."""

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    openai_api_key: SecretStr | None = Field(default=None, description="OpenAI API key")
    openai_model: str = Field(default="gpt-4o-mini", description="OpenAI chat model name")
    openai_temperature: float = Field(default=0.2, ge=0.0, le=1.5)

    tavily_api_key: SecretStr | None = Field(default=None, description="Tavily Search API key")
    serper_api_key: SecretStr | None = Field(default=None, description="Serper.dev Search API key")

    use_mock_mode: bool = Field(
        default=False,
        description="Force mock mode even when external API credentials exist.",
    )
    mask_pii_for_llm: bool = Field(
        default=True,
        description="Mask candidate PII before sending resume text to LLM providers.",
    )
    database_path: str = Field(
        default="data/job_applications.db",
        description="SQLite database file path.",
    )
    request_timeout_seconds: int = Field(default=20, ge=5, le=120)

    @staticmethod
    def _has_secret(secret: SecretStr | None) -> bool:
        if secret is None:
            return False
        value = secret.get_secret_value().strip()
        return bool(value) and not value.lower().startswith("your_")

    @property
    def has_openai_key(self) -> bool:
        return self._has_secret(self.openai_api_key)

    @property
    def has_tavily_key(self) -> bool:
        return self._has_secret(self.tavily_api_key)

    @property
    def has_serper_key(self) -> bool:
        return self._has_secret(self.serper_api_key)

    @property
    def is_llm_mock_mode(self) -> bool:
        return self.use_mock_mode or not self.has_openai_key

    @property
    def active_search_provider(self) -> Literal["tavily", "serper", "mock"]:
        if self.use_mock_mode:
            return "mock"
        if self.has_tavily_key:
            return "tavily"
        if self.has_serper_key:
            return "serper"
        return "mock"

    @property
    def has_search_api(self) -> bool:
        return self.active_search_provider != "mock"

    @property
    def resolved_database_path(self) -> Path:
        db_path = Path(self.database_path)
        if db_path.is_absolute():
            return db_path
        return PROJECT_ROOT / db_path

    def missing_credentials_notice(self) -> list[str]:
        """Return human-readable notes about missing external API keys."""
        notices: list[str] = []
        if not self.has_openai_key:
            notices.append(
                "OPENAI_API_KEY is not configured; AI agents are running in deterministic Mock Mode."
            )
        if not self.has_tavily_key and not self.has_serper_key:
            notices.append(
                "TAVILY_API_KEY (or SERPER_API_KEY) is not configured; job research uses local/mock sources."
            )
        return notices


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()


def build_settings(**overrides: object) -> Settings:
    """Create a fresh Settings instance with optional runtime overrides."""
    return Settings(**overrides)
