# built-in
import asyncio
import logging
import uuid
from datetime import UTC, datetime
from typing import Any

# third-party
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

# local
from relayrun.actions.registry import action_registry
from relayrun.core.config import Settings
from relayrun.core.models import (
    ExecutionStatus,
    IncomingEvent,
    IntegrationCredential,
    StepExecution,
    Workflow,
    WorkflowExecution,
)
from relayrun.core.observability import WORKFLOW_FAILURES
from relayrun.core.security import decrypt_value

logger = logging.getLogger(__name__)


def _resolve_action_config(
    session: Session,
    workflow: Workflow,
    config: dict[str, Any],
    settings: Settings,
) -> dict[str, Any]:
    resolved = dict(config)
    credential_id = resolved.pop("credential_id", None)
    if credential_id is None:
        return resolved
    try:
        credential_uuid = uuid.UUID(str(credential_id))
    except ValueError as exc:
        raise ValueError("credential_id must be a UUID") from exc
    credential = session.get(IntegrationCredential, credential_uuid)
    if credential is None or credential.organisation_id != workflow.organisation_id:
        raise ValueError("Credential not found")
    header_name = str(resolved.pop("credential_header", "Authorization"))
    prefix = str(resolved.pop("credential_prefix", "Bearer "))
    headers = dict(resolved.get("headers", {}))
    headers[header_name] = (
        f"{prefix}{decrypt_value(credential.encrypted_value, settings)}"
    )
    resolved["headers"] = headers
    return resolved


def run_execution(
    execution_id: uuid.UUID,
    settings: Settings,
    session_factory: sessionmaker[Session],
) -> None:
    with session_factory() as session:
        execution = session.get(WorkflowExecution, execution_id)
        if execution is None or execution.status == ExecutionStatus.succeeded:
            return
        event = session.get(IncomingEvent, execution.incoming_event_id)
        workflow = session.scalar(
            select(Workflow).where(Workflow.id == execution.workflow_id)
        )
        if event is None or workflow is None:
            return
        execution.status = ExecutionStatus.running
        execution.started_at = execution.started_at or datetime.now(UTC)
        execution.error = None
        session.commit()

        for step in workflow.steps:
            step_execution = session.scalar(
                select(StepExecution).where(
                    StepExecution.workflow_execution_id == execution.id,
                    StepExecution.workflow_step_id == step.id,
                )
            )
            if step_execution is None:
                step_execution = StepExecution(
                    workflow_execution_id=execution.id,
                    workflow_step_id=step.id,
                    status=ExecutionStatus.pending,
                    attempts=0,
                )
                session.add(step_execution)
            if step_execution.status == ExecutionStatus.succeeded:
                continue
            step_execution.status = ExecutionStatus.running
            step_execution.attempts += 1
            step_execution.started_at = datetime.now(UTC)
            session.commit()
            try:
                action_config = _resolve_action_config(
                    session, workflow, step.config, settings
                )
                output = asyncio.run(
                    action_registry.get(step.action_type).execute(
                        action_config, event.payload
                    )
                )
            except Exception as exc:
                WORKFLOW_FAILURES.inc()
                terminal = step_execution.attempts >= settings.action_max_attempts
                step_execution.status = (
                    ExecutionStatus.dead_letter if terminal else ExecutionStatus.failed
                )
                step_execution.error = str(exc)[:4000]
                step_execution.finished_at = datetime.now(UTC)
                execution.status = step_execution.status
                execution.error = step_execution.error
                execution.finished_at = datetime.now(UTC) if terminal else None
                session.commit()
                logger.exception(
                    "Workflow step failed",
                    extra={"execution_id": str(execution.id)},
                )
                if not terminal:
                    raise
                return
            step_execution.status = ExecutionStatus.succeeded
            step_execution.output = output
            step_execution.error = None
            step_execution.finished_at = datetime.now(UTC)
            session.commit()

        execution.status = ExecutionStatus.succeeded
        execution.error = None
        execution.finished_at = datetime.now(UTC)
        session.commit()
        logger.info(
            "Workflow execution succeeded",
            extra={"execution_id": str(execution.id)},
        )
