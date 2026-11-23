"""Application settings, read from environment variables (Master Plan Section 13.2)."""

from enum import StrEnum
from functools import lru_cache
from typing import Self

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class AppEnv(StrEnum):
    DEVELOPMENT = "development"
    STAGING = "staging"
    PRODUCTION = "production"


class Settings(BaseSettings):
    """Typed settings. Unknown variables are ignored; invalid values fail at start-up.

    Connection URLs are ``SecretStr`` so their passwords never appear in reprs or logs.
    """

    model_config = SettingsConfigDict(extra="ignore", frozen=True)

    app_env: AppEnv = AppEnv.DEVELOPMENT
    release_version: str = "0.0.0-dev"
    git_sha: str = "unknown"
    log_level: str = "INFO"
    database_url: SecretStr | None = None
    redis_url: SecretStr | None = None
    # Configurable default from Section 13.2, validated in Stage 2 (S8, S35).
    aq_stale_after_min: int = Field(default=120, ge=1)
    # Air-quality providers (Section 13.2). Open-Meteo's free tier is for development only.
    open_meteo_base_url: str = "https://air-quality-api.open-meteo.com"
    openaq_base_url: str = "https://api.openaq.org"
    openaq_api_key: SecretStr | None = None

    @property
    def is_production(self) -> bool:
        return self.app_env is AppEnv.PRODUCTION

    @model_validator(mode="after")
    def _deployed_environments_need_infrastructure(self) -> Self:
        if self.app_env is not AppEnv.DEVELOPMENT:
            required = {"DATABASE_URL": self.database_url, "REDIS_URL": self.redis_url}
            missing = [name for name, value in required.items() if value is None]
            if missing:
                raise ValueError(f"{', '.join(missing)} must be set when APP_ENV={self.app_env}")
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
