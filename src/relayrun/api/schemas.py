# built-in
import uuid
from datetime import datetime
from typing import Any, Literal

# third-party
from pydantic import BaseModel, ConfigDict, Field, model_validator

# local
from relayrun.actions.http import HttpActionConfig
from relayrun.core.models import ExecutionStatus


class StepCreate(BaseModel):
    action_type: Literal["log", "http_request"]
    config: dict[str, Any]

    @model_validator(mode="after")
    def validate_action_config(self) -> "StepCreate":
        if self.action_type == "http_request":
            parsed = HttpActionConfig.model_validate(self.config)
            sensitive_headers = {
                "authorization",
                "cookie",
                "proxy-authorization",
                "x-api-key",
            }
            if sensitive_headers.intersection(name.lower() for name in parsed.headers):
                raise ValueError(
                    "Sensitive HTTP headers must use an integration credential"
                )
        return self


class WorkflowCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    is_active: bool = True
    webhook_secret: str | None = Field(default=None, min_length=16, max_length=200)
    steps: list[StepCreate] = Field(min_length=1, max_length=20)


class WorkflowUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    is_active: bool | None = None
    webhook_secret: str | None = Field(default=None, min_length=16, max_length=200)
    steps: list[StepCreate] | None = Field(default=None, min_length=1, max_length=20)
    version: int = Field(ge=1)


class StepResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    position: int
    action_type: str
    config: dict[str, Any]


class WorkflowResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    is_active: bool
    webhook_token: str
    version: int
    steps: list[StepResponse]
    created_at: datetime
    updated_at: datetime


class WebhookResponse(BaseModel):
    execution_id: uuid.UUID
    status: ExecutionStatus
    duplicate: bool = False


class ExecutionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    workflow_id: uuid.UUID
    status: ExecutionStatus
    error: str | None
    started_at: datetime | None
    finished_at: datetime | None
    created_at: datetime


class StepExecutionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    workflow_step_id: uuid.UUID
    status: ExecutionStatus
    attempts: int
    output: dict[str, Any] | None
    error: str | None
    started_at: datetime | None
    finished_at: datetime | None


class ExecutionDetailResponse(ExecutionResponse):
    steps: list[StepExecutionResponse]


class CredentialCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    value: str = Field(min_length=1, max_length=10_000)


class CredentialResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    created_at: datetime


class ApiKeyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)


class ApiKeyCreated(BaseModel):
    id: uuid.UUID
    name: str
    key: str
    prefix: str
