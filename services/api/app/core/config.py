"""Application settings, read from environment variables (Master Plan Section 13.2)."""

from enum import StrEnum
from functools import lru_cache
from typing import Literal, Self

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
    # Configurable default from Section 13.2: no station-based index beyond this distance.
    aq_max_station_km: float = Field(default=10.0, gt=0)
    # Air-quality providers (Section 13.2). Open-Meteo's free tier is for development only.
    open_meteo_base_url: str = "https://air-quality-api.open-meteo.com"
    openaq_base_url: str = "https://api.openaq.org"
    openaq_api_key: SecretStr | None = None

    # Authentication (ADR-003). Keys are required outside development; there, missing keys are
    # replaced by random per-process keys (app.core.security.keys).
    secret_key: SecretStr | None = None
    jwt_signing_key: SecretStr | None = None
    jwt_key_id: str = Field(default="dev", min_length=1, max_length=40)
    field_encryption_key: SecretStr | None = None  # URL-safe base64 of 32 bytes
    field_encryption_key_id: str = Field(default="dev", min_length=1, max_length=40)
    # "console" logs codes (development only); "disabled" turns phone sign-in off. A real
    # provider is added once Saad chooses one (ADR-003 item 4).
    sms_provider: Literal["console", "disabled"] = "console"
    access_token_ttl_s: int = Field(default=600, ge=60, le=3600)
    session_ttl_days: int = Field(default=30, ge=1, le=90)
    otp_ttl_s: int = Field(default=300, ge=60, le=600)
    otp_max_attempts: int = Field(default=5, ge=1, le=10)
    # Rate limits (project targets, re-set after the first load baseline, Section 15.4).
    otp_requests_per_phone_per_hour: int = Field(default=5, ge=1)
    otp_requests_per_ip_per_hour: int = Field(default=20, ge=1)
    sign_in_attempts_per_ip_per_15_min: int = Field(default=30, ge=1)
    sign_in_attempts_per_identifier_per_15_min: int = Field(default=10, ge=1)
    api_requests_per_session_per_minute: int = Field(default=300, ge=1)

    # Track B gates (ADR-002 item 3; S48, S58). A sandbox serves only sandbox users and labelled
    # data and is never production. The Research Lab and the TB feature exist only in a sandbox;
    # the TB feature also stays off until gate G9 outside it.
    sandbox_mode: bool = False
    research_lab_enabled: bool = False
    tb_feature_enabled: bool = False
    # Sandbox image folder for Lung Check uploads (encrypted files); the R2 bucket replaces it.
    research_upload_dir: str | None = None
    # The released research model for Lung Check (a verified bundle folder, xray.inference.bundle)
    # and the approved alias it must carry. Without it every upload waits for the model.
    tb_model_bundle_dir: str | None = None
    tb_model_alias: str = "research-current"
    # Sandbox demo only: a looser glare limit than the frozen one, which was fitted on TBX11K and
    # rejects most real X-rays from other hospitals. Unset, the frozen gate is used unchanged.
    tb_demo_glare_max: float | None = Field(default=None, gt=0, lt=1)

    @property
    def is_production(self) -> bool:
        return self.app_env is AppEnv.PRODUCTION

    @model_validator(mode="after")
    def _research_only_in_a_sandbox(self) -> Self:
        if self.sandbox_mode and self.is_production:
            raise ValueError("SANDBOX_MODE cannot be on when APP_ENV=production")
        for name, enabled in (
            ("RESEARCH_LAB_ENABLED", self.research_lab_enabled),
            ("TB_FEATURE_ENABLED", self.tb_feature_enabled),
        ):
            if enabled and not self.sandbox_mode:
                raise ValueError(f"{name} needs SANDBOX_MODE (research is sandbox-only before G9)")
        if self.tb_model_bundle_dir and not self.tb_feature_enabled:
            raise ValueError("TB_MODEL_BUNDLE_DIR needs TB_FEATURE_ENABLED (sandbox only)")
        if self.tb_demo_glare_max is not None and not self.tb_model_bundle_dir:
            raise ValueError("TB_DEMO_GLARE_MAX needs TB_MODEL_BUNDLE_DIR (sandbox only)")
        return self

    @model_validator(mode="after")
    def _deployed_environments_need_infrastructure(self) -> Self:
        if self.app_env is not AppEnv.DEVELOPMENT:
            required = {"DATABASE_URL": self.database_url, "REDIS_URL": self.redis_url}
            required |= {
                "SECRET_KEY": self.secret_key,
                "JWT_SIGNING_KEY": self.jwt_signing_key,
                "FIELD_ENCRYPTION_KEY": self.field_encryption_key,
            }
            missing = [name for name, value in required.items() if value is None]
            if missing:
                raise ValueError(f"{', '.join(missing)} must be set when APP_ENV={self.app_env}")
            if self.sms_provider == "console":
                raise ValueError(
                    f"SMS_PROVIDER=console is for development only, not APP_ENV={self.app_env}"
                )
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
