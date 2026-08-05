# built-in
import uuid

# third-party
import dramatiq
from dramatiq.brokers.redis import RedisBroker

# local
from relayrun.core.config import Settings
from relayrun.core.database import SessionLocal
from relayrun.services.executions import run_execution

settings = Settings()
broker = RedisBroker(url=str(settings.redis_url))
dramatiq.set_broker(broker)


@dramatiq.actor(max_retries=5, min_backoff=1_000, max_backoff=60_000)
def execute_workflow(execution_id: str) -> None:
    run_execution(uuid.UUID(execution_id), settings, SessionLocal)


def enqueue_execution(execution_id: uuid.UUID) -> None:
    execute_workflow.send(str(execution_id))
