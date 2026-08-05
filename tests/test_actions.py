# built-in
import asyncio
import logging

# third-party
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

# local
from relayrun.actions.log import LogAction
from relayrun.actions.registry import action_registry
from relayrun.core.config import Settings
from relayrun.core.models import (
    ExecutionDispatch,
    ExecutionStatus,
    IncomingEvent,
    Organisation,
    StepExecution,
    Workflow,
    WorkflowExecution,
    WorkflowStep,
)
from relayrun.core.rate_limit import InMemoryWebhookRateLimiter
from relayrun.core.security import validate_public_http_url
from relayrun.services.executions import run_execution
from relayrun.services.outbox import recover_pending_dispatches


class FailingAction:
    async def execute(
        self, config: dict[str, object], event_data: dict[str, object]
    ) -> dict[str, object]:
        raise RuntimeError("permanent failure")


def test_http_action_blocks_private_networks() -> None:
    with pytest.raises(ValueError, match="non-public"):
        validate_public_http_url("http://127.0.0.1/admin")


def test_log_action_does_not_log_event_payload(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO)
    asyncio.run(
        LogAction().execute(
            {"message": "processed"},
            {"access_token": "must-not-appear-in-logs"},
        )
    )

    assert "must-not-appear-in-logs" not in caplog.text


def test_action_registry_rejects_unknown_actions() -> None:
    with pytest.raises(ValueError, match="Unknown action type"):
        action_registry.get("missing")


def test_in_memory_rate_limiter_enforces_the_limit() -> None:
    limiter = InMemoryWebhookRateLimiter(requests_per_minute=2)

    assert asyncio.run(limiter.allow("client")) is True
    assert asyncio.run(limiter.allow("client")) is True
    assert asyncio.run(limiter.allow("client")) is False


def test_worker_executes_log_step(session_factory: sessionmaker[Session]) -> None:
    with session_factory() as session:
        organisation = Organisation(name="Test")
        session.add(organisation)
        session.flush()
        workflow = Workflow(organisation_id=organisation.id, name="Test")
        workflow.steps = [
            WorkflowStep(position=1, action_type="log", config={"message": "processed"})
        ]
        session.add(workflow)
        session.flush()
        event = IncomingEvent(
            workflow_id=workflow.id, idempotency_key="event-1", payload={"ok": True}
        )
        session.add(event)
        session.flush()
        execution = WorkflowExecution(
            workflow_id=workflow.id, incoming_event_id=event.id
        )
        session.add(execution)
        session.commit()
        execution_id = execution.id

    run_execution(execution_id, Settings(environment="test"), session_factory)

    with session_factory() as session:
        completed = session.get(WorkflowExecution, execution_id)
        assert completed is not None
        assert completed.status == ExecutionStatus.succeeded


def test_worker_dead_letters_terminal_failure(
    session_factory: sessionmaker[Session],
) -> None:
    action_registry.register("always_fail", FailingAction())
    with session_factory() as session:
        organisation = Organisation(name="Test")
        session.add(organisation)
        session.flush()
        workflow = Workflow(organisation_id=organisation.id, name="Failure")
        workflow.steps = [
            WorkflowStep(position=1, action_type="always_fail", config={})
        ]
        session.add(workflow)
        session.flush()
        event = IncomingEvent(
            workflow_id=workflow.id, idempotency_key="failure-1", payload={}
        )
        session.add(event)
        session.flush()
        execution = WorkflowExecution(
            workflow_id=workflow.id, incoming_event_id=event.id
        )
        session.add(execution)
        session.commit()
        execution_id = execution.id

    run_execution(
        execution_id,
        Settings(environment="test", action_max_attempts=1),
        session_factory,
    )

    with session_factory() as session:
        completed = session.get(WorkflowExecution, execution_id)
        step = session.scalar(
            select(StepExecution).where(
                StepExecution.workflow_execution_id == execution_id
            )
        )
        assert completed is not None
        assert completed.status == ExecutionStatus.dead_letter
        assert step is not None
        assert step.attempts == 1


def test_outbox_recovers_after_queue_failure(
    session_factory: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch
) -> None:
    with session_factory() as session:
        organisation = Organisation(name="Test")
        session.add(organisation)
        session.flush()
        workflow = Workflow(organisation_id=organisation.id, name="Outbox")
        workflow.steps = [
            WorkflowStep(position=1, action_type="log", config={"message": "ok"})
        ]
        session.add(workflow)
        session.flush()
        event = IncomingEvent(
            workflow_id=workflow.id, idempotency_key="outbox-1", payload={}
        )
        session.add(event)
        session.flush()
        execution = WorkflowExecution(
            workflow_id=workflow.id, incoming_event_id=event.id
        )
        session.add(execution)
        session.flush()
        dispatch = ExecutionDispatch(execution_id=execution.id)
        session.add(dispatch)
        session.commit()
        dispatch_id = dispatch.id
        execution_id = execution.id

    def unavailable(_execution_id: object) -> None:
        raise RuntimeError("broker unavailable")

    monkeypatch.setattr("relayrun.services.outbox.enqueue_execution", unavailable)
    assert recover_pending_dispatches(session_factory) == 0

    queued: list[object] = []
    monkeypatch.setattr("relayrun.services.outbox.enqueue_execution", queued.append)
    assert recover_pending_dispatches(session_factory) == 1
    assert queued == [execution_id]
    with session_factory() as session:
        recovered = session.get(ExecutionDispatch, dispatch_id)
        assert recovered is not None
        assert recovered.status == "published"
        assert recovered.attempts == 2
