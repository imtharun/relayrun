# built-in
from collections.abc import Generator

# third-party
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

# local
from relayrun.core.config import Settings


def create_database_engine(settings: Settings) -> Engine:
    return create_engine(
        str(settings.database_url),
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=10,
    )


_settings = Settings()
engine = create_database_engine(_settings)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def get_session() -> Generator[Session, None, None]:
    with SessionLocal() as session:
        yield session
