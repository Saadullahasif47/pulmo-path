"""Application settings, read from environment variables (Master Plan Section 13.2)."""

from enum import StrEnum
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class AppEnv(StrEnum):
    DEVELOPMENT = "development"
    STAGING = "staging"
    PRODUCTION = "production"


class Settings(BaseSettings):
    """Typed settings. Unknown environment variables are ignored; invalid values fail at start-up."""

    model_config = SettingsConfigDict(extra="ignore", frozen=True)

    app_env: AppEnv = AppEnv.DEVELOPMENT
    release_version: str = "0.0.0-dev"
    git_sha: str = "unknown"
    log_level: str = "INFO"

    @property
    def is_production(self) -> bool:
        return self.app_env is AppEnv.PRODUCTION


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
