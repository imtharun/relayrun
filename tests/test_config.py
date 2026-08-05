# third-party
import pytest
from pydantic import ValidationError

# local
from relayrun.core.config import Settings

SETTINGS_ENVIRONMENT_VARIABLES = (
    "RELAYRUN_APP_NAME",
    "RELAYRUN_ENVIRONMENT",
    "RELAYRUN_DEBUG",
    "RELAYRUN_DATABASE_URL",
)


def test_settings_uses_default(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    expected_url = "postgresql+psycopg://relayrun:relayrun_dev@localhost:5433/relayrun"
    for variable_name in SETTINGS_ENVIRONMENT_VARIABLES:
        monkeypatch.delenv(variable_name, raising=False)

    settings = Settings()

    assert settings.app_name == "RelayRun"
    assert settings.environment == "development"
    assert settings.debug is False
    assert str(settings.database_url) == expected_url


def test_environment_variables_override_defaults(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("RELAYRUN_APP_NAME", "Test RelayRun")
    monkeypatch.setenv("RELAYRUN_ENVIRONMENT", "test")
    monkeypatch.setenv("RELAYRUN_DEBUG", "true")
    monkeypatch.setenv(
        "RELAYRUN_DATABASE_URL",
        "postgresql+psycopg://test_user:test_password@localhost:5433/test_db",
    )

    settings = Settings()

    assert settings.app_name == "Test RelayRun"
    assert settings.environment == "test"
    assert settings.debug is True
    assert str(settings.database_url) == (
        "postgresql+psycopg://test_user:test_password@localhost:5433/test_db"
    )


def test_render_database_url_selects_psycopg_driver(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(
        "RELAYRUN_DATABASE_URL",
        "postgresql://relayrun:secret@render.internal:5432/relayrun",
    )
    settings = Settings()

    assert str(settings.database_url).startswith("postgresql+psycopg://")


def test_invalid_environment_is_rejected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("RELAYRUN_ENVIRONMENT", "staging")

    with pytest.raises(ValidationError):
        Settings()


def test_invalid_database_url_is_rejected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(
        "RELAYRUN_DATABASE_URL",
        "not-a-database-url",
    )

    with pytest.raises(ValidationError):
        Settings()


def test_production_rejects_development_secrets() -> None:
    with pytest.raises(ValidationError, match="Production requires"):
        Settings(environment="production")
