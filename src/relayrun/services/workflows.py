# built-in
import uuid

# third-party
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError

# local
from relayrun.api.schemas import StepCreate, WorkflowCreate, WorkflowUpdate
from relayrun.core.config import Settings
from relayrun.core.models import Workflow, WorkflowStep
from relayrun.core.security import AuthContext, encrypt_value


def get_workflow(
    session: Session, auth: AuthContext, workflow_id: uuid.UUID
) -> Workflow | None:
    return session.scalar(
        select(Workflow).where(
            Workflow.id == workflow_id, Workflow.organisation_id == auth.organisation_id
        )
    )


def list_workflows(session: Session, auth: AuthContext) -> list[Workflow]:
    return list(
        session.scalars(
            select(Workflow)
            .where(Workflow.organisation_id == auth.organisation_id)
            .order_by(Workflow.created_at.desc())
        )
    )


def _replace_steps(workflow: Workflow, steps: list[StepCreate]) -> None:
    workflow.steps = [
        WorkflowStep(
            position=position, action_type=step.action_type, config=step.config
        )
        for position, step in enumerate(steps, start=1)
    ]


def create_workflow(
    session: Session, auth: AuthContext, data: WorkflowCreate, settings: Settings
) -> Workflow:
    workflow = Workflow(
        organisation_id=auth.organisation_id,
        name=data.name,
        is_active=data.is_active,
        webhook_secret_encrypted=encrypt_value(data.webhook_secret, settings)
        if data.webhook_secret
        else None,
    )
    _replace_steps(workflow, data.steps)
    session.add(workflow)
    session.commit()
    session.refresh(workflow)
    return workflow


def update_workflow(
    session: Session, workflow: Workflow, data: WorkflowUpdate, settings: Settings
) -> Workflow:
    if workflow.version != data.version:
        raise RuntimeError("Workflow was modified by another request")
    if data.name is not None:
        workflow.name = data.name
    if data.is_active is not None:
        workflow.is_active = data.is_active
    if data.webhook_secret is not None:
        workflow.webhook_secret_encrypted = encrypt_value(data.webhook_secret, settings)
    if data.steps is not None:
        _replace_steps(workflow, data.steps)
    workflow.version += 1
    try:
        session.commit()
    except StaleDataError as exc:
        session.rollback()
        raise RuntimeError("Workflow was modified by another request") from exc
    session.refresh(workflow)
    return workflow
