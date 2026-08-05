# built-in
from typing import Literal

# third-party
from pydantic import (
    AnyUrl,
    Field,
    PostgresDsn,
    SecretStr,
    field_validator,
    model_validator,
)
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="RELAYRUN_")

    app_name: str = "RelayRun"
    environment: Literal["development", "test", "production"] = "development"
    debug: bool = False
    database_url: PostgresDsn = PostgresDsn(
        "postgresql+psycopg://relayrun:relayrun_dev@localhost:5433/relayrun"
    )
    redis_url: AnyUrl = AnyUrl("redis://localhost:6379/0")
    bootstrap_api_key: SecretStr = SecretStr("relayrun-local-api-key")
    encryption_key: SecretStr = SecretStr(
        "MDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDA="
    )
    max_request_size_bytes: int = Field(default=1_048_576, ge=1_024)
    webhook_rate_limit_per_minute: int = Field(default=120, ge=1)
    action_max_attempts: int = Field(default=5, ge=1, le=20)
    outbox_sweep_interval_seconds: int = Field(default=15, ge=0, le=3_600)

    @field_validator("database_url", mode="before")
    @classmethod
    def select_psycopg_driver(cls, value: object) -> object:
        # Render provides a generic PostgreSQL URL. SQLAlchemy otherwise selects
        # psycopg2, while RelayRun intentionally installs psycopg 3.
        if isinstance(value, str) and value.startswith("postgresql://"):
            return value.replace("postgresql://", "postgresql+psycopg://", 1)
        return value

    @model_validator(mode="after")
    def reject_development_secrets_in_production(self) -> "Settings":
        if self.environment != "production":
            return self
        if self.bootstrap_api_key.get_secret_value() == "relayrun-local-api-key":
            raise ValueError("Production requires RELAYRUN_BOOTSTRAP_API_KEY")
        if self.encryption_key.get_secret_value() == (
            "MDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDA="
        ):
            raise ValueError("Production requires RELAYRUN_ENCRYPTION_KEY")
        return self
