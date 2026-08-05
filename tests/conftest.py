# built-in
from collections.abc import Generator
from typing import Any

# third-party
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

# local
from relayrun.core.config import Settings
from relayrun.core.database import get_session
from relayrun.core.models import Base
from relayrun.main import create_app


@pytest.fixture
def session_factory() -> Generator[sessionmaker[Session], None, None]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    yield factory
    engine.dispose()


@pytest.fixture
def client(
    session_factory: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[TestClient, None, None]:
    settings = Settings(
        environment="test",
        bootstrap_api_key=SecretStr("test-api-key"),
        outbox_sweep_interval_seconds=0,
    )
    application = create_app(settings)

    def override_session() -> Generator[Session, None, None]:
        with session_factory() as session:
            yield session

    queued: list[Any] = []
    monkeypatch.setattr("relayrun.services.outbox.enqueue_execution", queued.append)
    application.dependency_overrides[get_session] = override_session
    application.state.queued_executions = queued
    with TestClient(application) as test_client:
        yield test_client
