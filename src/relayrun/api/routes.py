# built-in
import hashlib
import json
import uuid

# third-party
from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

# local
from relayrun.api.schemas import (
    ApiKeyCreate,
    ApiKeyCreated,
    CredentialCreate,
    CredentialResponse,
    ExecutionDetailResponse,
    ExecutionResponse,
    StepExecutionResponse,
    WebhookResponse,
    WorkflowCreate,
    WorkflowResponse,
    WorkflowUpdate,
)
from relayrun.core.database import get_session
from relayrun.core.models import (
    ApiKey,
    ExecutionDispatch,
    IncomingEvent,
    IntegrationCredential,
    StepExecution,
    Workflow,
    WorkflowExecution,
)
from relayrun.core.observability import metrics_response
from relayrun.core.security import (
    AuthContext,
    decrypt_value,
    encrypt_value,
    generate_api_key,
    get_settings,
    hash_api_key,
    require_api_key,
    verify_webhook_signature,
)
from relayrun.services.outbox import publish_dispatch
from relayrun.services.workflows import (
    create_workflow,
    get_workflow,
    list_workflows,
    update_workflow,
)

router = APIRouter()


@router.get("/health/live")
def liveness() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/health/ready")
def readiness(session: Session = Depends(get_session)) -> dict[str, str]:
    try:
        session.execute(text("SELECT 1"))
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Database is unavailable") from exc
    return {"status": "ready"}


@router.get("/metrics", include_in_schema=False)
def metrics(_auth: AuthContext = Depends(require_api_key)) -> Response:
    return metrics_response()


@router.post("/api/v1/workflows", response_model=WorkflowResponse, status_code=201)
def create_workflow_route(
    data: WorkflowCreate,
    request: Request,
    auth: AuthContext = Depends(require_api_key),
    session: Session = Depends(get_session),
) -> Workflow:
    return create_workflow(session, auth, data, get_settings(request))


@router.get("/api/v1/workflows", response_model=list[WorkflowResponse])
def list_workflows_route(
    auth: AuthContext = Depends(require_api_key),
    session: Session = Depends(get_session),
) -> list[Workflow]:
    return list_workflows(session, auth)


@router.get("/api/v1/workflows/{workflow_id}", response_model=WorkflowResponse)
def get_workflow_route(
    workflow_id: uuid.UUID,
    auth: AuthContext = Depends(require_api_key),
    session: Session = Depends(get_session),
) -> Workflow:
    workflow = get_workflow(session, auth, workflow_id)
    if workflow is None:
        raise HTTPException(status_code=404, detail="Workflow not found")
    return workflow


@router.put("/api/v1/workflows/{workflow_id}", response_model=WorkflowResponse)
def update_workflow_route(
    workflow_id: uuid.UUID,
    data: WorkflowUpdate,
    request: Request,
    auth: AuthContext = Depends(require_api_key),
    session: Session = Depends(get_session),
) -> Workflow:
    workflow = get_workflow(session, auth, workflow_id)
    if workflow is None:
        raise HTTPException(status_code=404, detail="Workflow not found")
    try:
        return update_workflow(session, workflow, data, get_settings(request))
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.delete("/api/v1/workflows/{workflow_id}", status_code=204)
def delete_workflow_route(
    workflow_id: uuid.UUID,
    auth: AuthContext = Depends(require_api_key),
    session: Session = Depends(get_session),
) -> Response:
    workflow = get_workflow(session, auth, workflow_id)
    if workflow is None:
        raise HTTPException(status_code=404, detail="Workflow not found")
    session.delete(workflow)
    session.commit()
    return Response(status_code=204)


@router.post("/hooks/{webhook_token}", response_model=WebhookResponse, status_code=202)
async def receive_webhook(
    webhook_token: str,
    request: Request,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    signature: str | None = Header(default=None, alias="X-RelayRun-Signature"),
    session: Session = Depends(get_session),
) -> WebhookResponse:
    workflow = session.scalar(
        select(Workflow).where(
            Workflow.webhook_token == webhook_token, Workflow.is_active.is_(True)
        )
    )
    if workflow is None:
        raise HTTPException(status_code=404, detail="Webhook not found")
    raw_body = await request.body()
    settings = get_settings(request)
    if workflow.webhook_secret_encrypted:
        secret = decrypt_value(workflow.webhook_secret_encrypted, settings)
        if not verify_webhook_signature(raw_body, secret, signature):
            raise HTTPException(status_code=401, detail="Invalid webhook signature")
    try:
        payload = json.loads(raw_body)
    except json.JSONDecodeError as exc:
        raise HTTPException(
            status_code=400, detail="Webhook body must be valid JSON"
        ) from exc
    if not isinstance(payload, dict):
        raise HTTPException(
            status_code=422, detail="Webhook body must be a JSON object"
        )
    key = idempotency_key or hashlib.sha256(raw_body).hexdigest()
    existing = session.scalar(
        select(IncomingEvent).where(
            IncomingEvent.workflow_id == workflow.id,
            IncomingEvent.idempotency_key == key,
        )
    )
    if existing is not None:
        execution = session.scalar(
            select(WorkflowExecution).where(
                WorkflowExecution.incoming_event_id == existing.id
            )
        )
        if execution is None:
            raise HTTPException(status_code=500, detail="Execution record is missing")
        dispatch = session.scalar(
            select(ExecutionDispatch).where(
                ExecutionDispatch.execution_id == execution.id
            )
        )
        if dispatch is not None and dispatch.status == "pending":
            try:
                publish_dispatch(session, dispatch)
            except Exception as exc:
                raise HTTPException(
                    status_code=503,
                    detail="Event stored but worker queue is unavailable",
                ) from exc
        return WebhookResponse(
            execution_id=execution.id, status=execution.status, duplicate=True
        )
    event = IncomingEvent(workflow_id=workflow.id, idempotency_key=key, payload=payload)
    session.add(event)
    session.flush()
    execution = WorkflowExecution(workflow_id=workflow.id, incoming_event_id=event.id)
    session.add(execution)
    session.flush()
    dispatch = ExecutionDispatch(execution_id=execution.id)
    session.add(dispatch)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(status_code=409, detail="Duplicate event") from None
    try:
        publish_dispatch(session, dispatch)
    except Exception as exc:
        raise HTTPException(
            status_code=503, detail="Event stored but worker queue is unavailable"
        ) from exc
    return WebhookResponse(execution_id=execution.id, status=execution.status)


@router.get("/api/v1/executions", response_model=list[ExecutionResponse])
def list_executions(
    auth: AuthContext = Depends(require_api_key),
    session: Session = Depends(get_session),
) -> list[WorkflowExecution]:
    statement = (
        select(WorkflowExecution)
        .join(Workflow)
        .where(Workflow.organisation_id == auth.organisation_id)
        .order_by(WorkflowExecution.created_at.desc())
        .limit(100)
    )
    return list(session.scalars(statement))


@router.get("/api/v1/executions/{execution_id}", response_model=ExecutionDetailResponse)
def get_execution_detail(
    execution_id: uuid.UUID,
    auth: AuthContext = Depends(require_api_key),
    session: Session = Depends(get_session),
) -> ExecutionDetailResponse:
    execution = session.scalar(
        select(WorkflowExecution)
        .join(Workflow)
        .where(
            WorkflowExecution.id == execution_id,
            Workflow.organisation_id == auth.organisation_id,
        )
    )
    if execution is None:
        raise HTTPException(status_code=404, detail="Execution not found")
    steps = list(
        session.scalars(
            select(StepExecution).where(
                StepExecution.workflow_execution_id == execution.id
            )
        )
    )
    return ExecutionDetailResponse(
        **ExecutionResponse.model_validate(execution).model_dump(),
        steps=[StepExecutionResponse.model_validate(step) for step in steps],
    )


@router.post("/api/v1/credentials", response_model=CredentialResponse, status_code=201)
def create_credential(
    data: CredentialCreate,
    request: Request,
    auth: AuthContext = Depends(require_api_key),
    session: Session = Depends(get_session),
) -> IntegrationCredential:
    credential = IntegrationCredential(
        organisation_id=auth.organisation_id,
        name=data.name,
        encrypted_value=encrypt_value(data.value, get_settings(request)),
    )
    session.add(credential)
    session.commit()
    session.refresh(credential)
    return credential


@router.get("/api/v1/credentials", response_model=list[CredentialResponse])
def list_credentials(
    auth: AuthContext = Depends(require_api_key),
    session: Session = Depends(get_session),
) -> list[IntegrationCredential]:
    return list(
        session.scalars(
            select(IntegrationCredential).where(
                IntegrationCredential.organisation_id == auth.organisation_id
            )
        )
    )


@router.post("/api/v1/api-keys", response_model=ApiKeyCreated, status_code=201)
def create_api_key(
    data: ApiKeyCreate,
    auth: AuthContext = Depends(require_api_key),
    session: Session = Depends(get_session),
) -> ApiKeyCreated:
    raw_key = generate_api_key()
    key = ApiKey(
        organisation_id=auth.organisation_id,
        user_id=auth.user_id,
        name=data.name,
        prefix=raw_key[:12],
        key_hash=hash_api_key(raw_key),
    )
    session.add(key)
    session.commit()
    session.refresh(key)
    return ApiKeyCreated(id=key.id, name=key.name, key=raw_key, prefix=key.prefix)
