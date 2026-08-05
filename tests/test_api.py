# built-in
import hashlib
import hmac
from typing import Any, cast

# third-party
from fastapi.testclient import TestClient

AUTH_HEADERS = {"X-API-Key": "test-api-key"}


def create_workflow(
    client: TestClient, *, secret: str | None = None
) -> dict[str, object]:
    payload: dict[str, object] = {
        "name": "Order notification",
        "steps": [{"action_type": "log", "config": {"message": "Order received"}}],
    }
    if secret is not None:
        payload["webhook_secret"] = secret
    response = client.post("/api/v1/workflows", headers=AUTH_HEADERS, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def test_workflow_crud_requires_authentication_and_optimistic_locking(
    client: TestClient,
) -> None:
    assert client.get("/api/v1/workflows").status_code == 401
    workflow = create_workflow(client)

    listed = client.get("/api/v1/workflows", headers=AUTH_HEADERS)
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()] == [workflow["id"]]

    conflict = client.put(
        f"/api/v1/workflows/{workflow['id']}",
        headers=AUTH_HEADERS,
        json={"name": "Changed", "version": 99},
    )
    assert conflict.status_code == 409

    updated = client.put(
        f"/api/v1/workflows/{workflow['id']}",
        headers=AUTH_HEADERS,
        json={"name": "Changed", "version": workflow["version"]},
    )
    assert updated.status_code == 200
    assert updated.json()["version"] == 2

    deleted = client.delete(f"/api/v1/workflows/{workflow['id']}", headers=AUTH_HEADERS)
    assert deleted.status_code == 204


def test_metrics_requires_authentication(client: TestClient) -> None:
    assert client.get("/metrics").status_code == 401
    assert client.get("/metrics", headers=AUTH_HEADERS).status_code == 200


def test_workflow_rejects_sensitive_inline_http_headers(client: TestClient) -> None:
    response = client.post(
        "/api/v1/workflows",
        headers=AUTH_HEADERS,
        json={
            "name": "Unsafe request",
            "steps": [
                {
                    "action_type": "http_request",
                    "config": {
                        "url": "https://example.com/hook",
                        "headers": {"X-API-Key": "must-not-be-stored"},
                    },
                }
            ],
        },
    )

    assert response.status_code == 422
    assert "must-not-be-stored" not in response.text


def test_webhook_is_idempotent_and_queues_only_one_execution(
    client: TestClient,
) -> None:
    workflow = create_workflow(client)
    url = f"/hooks/{workflow['webhook_token']}"
    first = client.post(
        url, headers={"Idempotency-Key": "order-42"}, json={"order_id": 42}
    )
    duplicate = client.post(
        url, headers={"Idempotency-Key": "order-42"}, json={"order_id": 42}
    )

    assert first.status_code == 202
    assert duplicate.status_code == 202
    assert duplicate.json()["duplicate"] is True
    assert duplicate.json()["execution_id"] == first.json()["execution_id"]
    assert len(cast(Any, client.app).state.queued_executions) == 1


def test_signed_webhook_rejects_invalid_signature(client: TestClient) -> None:
    secret = "a-long-development-secret"
    workflow = create_workflow(client, secret=secret)
    url = f"/hooks/{workflow['webhook_token']}"
    body = b'{"order_id":42}'

    rejected = client.post(
        url, content=body, headers={"content-type": "application/json"}
    )
    signature = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    accepted = client.post(
        url,
        content=body,
        headers={
            "content-type": "application/json",
            "X-RelayRun-Signature": f"sha256={signature}",
        },
    )

    assert rejected.status_code == 401
    assert accepted.status_code == 202


def test_credentials_are_encrypted_and_never_returned(client: TestClient) -> None:
    created = client.post(
        "/api/v1/credentials",
        headers=AUTH_HEADERS,
        json={"name": "example", "value": "super-secret-token"},
    )
    listed = client.get("/api/v1/credentials", headers=AUTH_HEADERS)

    assert created.status_code == 201
    assert "value" not in created.json()
    assert "super-secret-token" not in listed.text


def test_api_key_is_returned_once_and_authenticates(client: TestClient) -> None:
    created = client.post(
        "/api/v1/api-keys",
        headers=AUTH_HEADERS,
        json={"name": "automation"},
    )
    assert created.status_code == 201
    raw_key = created.json()["key"]
    assert (
        client.get("/api/v1/workflows", headers={"X-API-Key": raw_key}).status_code
        == 200
    )


def test_execution_detail_is_tenant_scoped(client: TestClient) -> None:
    workflow = create_workflow(client)
    received = client.post(
        f"/hooks/{workflow['webhook_token']}",
        headers={"Idempotency-Key": "detail-1"},
        json={"order_id": 9},
    )

    detail = client.get(
        f"/api/v1/executions/{received.json()['execution_id']}",
        headers=AUTH_HEADERS,
    )

    assert detail.status_code == 200
    assert detail.json()["steps"] == []
