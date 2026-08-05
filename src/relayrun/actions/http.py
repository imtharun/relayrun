# built-in
from typing import Any, Literal

# third-party
import httpx2 as httpx
from pydantic import BaseModel, Field, HttpUrl

# local
from relayrun.actions.base import ActionExecutionError
from relayrun.core.security import validate_public_http_url


class HttpActionConfig(BaseModel):
    url: HttpUrl
    method: Literal["GET", "POST", "PUT", "PATCH", "DELETE"] = "POST"
    headers: dict[str, str] = Field(default_factory=dict)
    timeout_seconds: float = Field(default=10, ge=0.1, le=30)


class HttpRequestAction:
    async def execute(
        self, config: dict[str, Any], event_data: dict[str, Any]
    ) -> dict[str, Any]:
        parsed = HttpActionConfig.model_validate(config)
        url = str(parsed.url)
        validate_public_http_url(url)
        try:
            async with httpx.AsyncClient(
                follow_redirects=False, timeout=parsed.timeout_seconds
            ) as client:
                response = await client.request(
                    parsed.method,
                    url,
                    headers=parsed.headers,
                    json=event_data,
                )
                response.raise_for_status()
        except httpx.HTTPError as exc:
            raise ActionExecutionError(f"HTTP action failed: {exc}") from exc
        return {
            "status_code": response.status_code,
        }
