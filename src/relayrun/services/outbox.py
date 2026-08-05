# built-in
import logging
import uuid
from datetime import UTC, datetime

# third-party
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

# local
from relayrun.core.models import ExecutionDispatch
from relayrun.worker import enqueue_execution

logger = logging.getLogger(__name__)


def record_publish_result(
    session: Session,
    dispatch: ExecutionDispatch,
    error: Exception | None,
) -> None:
    dispatch.attempts += 1
    if error is None:
        dispatch.status = "published"
        dispatch.last_error = None
        dispatch.published_at = datetime.now(UTC)
    else:
        dispatch.status = "pending"
        dispatch.last_error = str(error)[:4000]
    session.commit()


def publish_dispatch(session: Session, dispatch: ExecutionDispatch) -> None:
    error: Exception | None = None
    try:
        enqueue_execution(dispatch.execution_id)
    except Exception as exc:  # noqa: BLE001 - persist any broker boundary failure
        error = exc
    record_publish_result(session, dispatch, error)
    if error is not None:
        raise error


def recover_pending_dispatches(
    session_factory: sessionmaker[Session], limit: int = 100
) -> int:
    with session_factory() as session:
        dispatch_ids = list(
            session.scalars(
                select(ExecutionDispatch.id)
                .where(ExecutionDispatch.status == "pending")
                .order_by(ExecutionDispatch.created_at)
                .limit(limit)
            )
        )

    published = 0
    for dispatch_id in dispatch_ids:
        with session_factory() as session:
            dispatch = session.get(ExecutionDispatch, uuid.UUID(str(dispatch_id)))
            if dispatch is None or dispatch.status != "pending":
                continue
            try:
                publish_dispatch(session, dispatch)
            except Exception:
                logger.exception(
                    "Pending execution dispatch could not be published",
                    extra={"execution_id": str(dispatch.execution_id)},
                )
            else:
                published += 1
    return published
