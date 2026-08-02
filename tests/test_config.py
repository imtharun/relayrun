# third-party
import pytest
from pydantic import ValidationError

# local
from relayrun.core.config import Settings

SETTINGS_ENVIRONMENT_VARIABLES = (
    "RELAYRUN_APP_NAME",
    "RELAYRUN_ENVIRONMENT",
    "RELAYRUN_DEBUG",
)


def test_settings_uses_default(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for variable_name in SETTINGS_ENVIRONMENT_VARIABLES:
        monkeypatch.delenv(variable_name, raising=False)

    settings = Settings()

    assert settings.app_name == "RelayRun"
    assert settings.environment == "development"
    assert settings.debug is False


def test_environment_variables_override_defaults(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("RELAYRUN_APP_NAME", "Test RelayRun")
    monkeypatch.setenv("RELAYRUN_ENVIRONMENT", "test")
    monkeypatch.setenv("RELAYRUN_DEBUG", "true")

    settings = Settings()

    assert settings.app_name == "Test RelayRun"
    assert settings.environment == "test"
    assert settings.debug is True


def test_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("RELAYRUN_ENVIRONMENT", "staging")

    with pytest.raises(ValidationError):
        Settings()
