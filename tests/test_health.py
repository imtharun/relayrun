# third-party
from fastapi.testclient import TestClient

# local
from relayrun.core.config import Settings
from relayrun.main import app, create_app

client = TestClient(app=app)


def test_liveness_returns_ok() -> None:
    response = client.get("/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_create_app_uses_supplied_settings() -> None:
    settings = Settings(
        app_name="Test RelayRun",
        environment="test",
        debug=True,
    )

    application = create_app(settings)
    client = TestClient(app=application)
    response = client.get("/health/live")

    assert application.title == "Test RelayRun"
    assert application.debug is True
    assert response.status_code == 200
