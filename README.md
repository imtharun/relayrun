# RelayRun

RelayRun is a modular-monolith workflow automation platform. It accepts JSON
webhooks, stores events durably, executes configured actions in background
workers, retries failures, and exposes execution history through REST APIs and
a Vercel-ready Next.js control room.

The MVP supports:

- Generic webhook triggers with signatures, request limits, rate limiting, and
  idempotency keys.
- Log-message and generic HTTP-request actions.
- PostgreSQL execution history and Redis/Dramatiq background jobs.
- Bounded exponential-backoff retries and dead-letter state.
- Organisation-scoped API keys and encrypted integration credentials.
- Structured logs, request IDs, Prometheus metrics, and readiness checks.
- Redacted validation errors and logs that never copy webhook payloads.
- Responsive workflow, execution, credential, and API-key management UI.

## Architecture

```text
External app -> FastAPI -> PostgreSQL -> Redis -> Dramatiq worker
                    |                         |
Vercel UI -> secure proxy -> execution API <--+
```

PostgreSQL is the source of truth. Redis carries job notifications only. The
API commits an event and pending execution before enqueueing it, so a broker
failure does not discard the received event.

## Quick start with Docker Compose

Requirements: Docker with Compose.

```sh
docker compose up --build
```

Compose starts PostgreSQL, Redis, runs `alembic upgrade head`, then starts the
API and worker. The API is available at `http://127.0.0.1:8000`; Swagger is at
`http://127.0.0.1:8000/docs`.

Development authentication uses:

```text
X-API-Key: relayrun-local-api-key
```

This key and all Compose credentials are local-development defaults. Override
them outside local development.

Stop services without deleting data:

```sh
docker compose down
```

## Local development

Install dependencies and start infrastructure:

```sh
uv sync
docker compose up -d db redis
uv run alembic upgrade head
uv run uvicorn relayrun.main:app --reload --reload-dir src
```

In another terminal, start the worker:

```sh
uv run dramatiq relayrun.worker
```

The Docker database is published on host port `5433` because this development
machine already uses `5432`. Containers connect internally on `db:5432`.

### macOS Miniforge import workaround

On the affected setup, macOS can mark `.venv` files hidden and Python then
ignores the editable `relayrun.pth` file. Repair it with:

```sh
chflags -R nohidden .venv
```

If uv immediately restores the metadata, use `uv run --no-sync ...` after
synchronization, or set `PYTHONPATH=src` for the local command. Docker installs
RelayRun normally and is unaffected.

## Configuration

Copy `.env.example` as a starting point. Settings use the `RELAYRUN_` prefix.

| Variable | Development default | Purpose |
| --- | --- | --- |
| `RELAYRUN_ENVIRONMENT` | `development` | `development`, `test`, or `production` |
| `RELAYRUN_DATABASE_URL` | PostgreSQL on `localhost:5433` | SQLAlchemy DSN |
| `RELAYRUN_REDIS_URL` | `redis://localhost:6379/0` | Dramatiq broker |
| `RELAYRUN_BOOTSTRAP_API_KEY` | Local key | Initial development authentication |
| `RELAYRUN_ENCRYPTION_KEY` | Local Fernet key | Encrypt credentials and webhook secrets |
| `RELAYRUN_MAX_REQUEST_SIZE_BYTES` | `1048576` | Request-size limit |
| `RELAYRUN_WEBHOOK_RATE_LIMIT_PER_MINUTE` | `120` | Per-process webhook limit |
| `RELAYRUN_ACTION_MAX_ATTEMPTS` | `5` | Dead-letter threshold |
| `RELAYRUN_OUTBOX_SWEEP_INTERVAL_SECONDS` | `15` | Retry pending queue publications |

Production must provide new API and Fernet keys. Changing the Fernet key makes
existing encrypted values unreadable, so manage it through a secret manager.

## Render deployment

The root `render.yaml` is a Blueprint for a portfolio/hobby deployment in
Singapore. Import the repository as a new Blueprint in Render. It creates a
free web service, a free Postgres database, and a free Key Value instance. The
web service runs migrations, the API, and one worker under a small process
supervisor.

After the first deploy, copy `RELAYRUN_BOOTSTRAP_API_KEY` from the Render service
environment into your password manager. It is the initial management key and
must never be exposed through a frontend `NEXT_PUBLIC_*` variable. Render
generates both this key and the Fernet encryption key; neither is stored in the
repository.

The free topology is deliberately a demo topology. Render can spin the web
service down after inactivity, free Postgres expires after 30 days, and free
Key Value storage is not persistent. Before real production traffic, use a paid
Postgres plan and a separate paid background worker, then add a durable outbox
recovery path. See `docs/decisions/0003-use-a-single-service-render-demo.md`.

## API workflow

Create a workflow:

```sh
curl -X POST http://127.0.0.1:8000/api/v1/workflows \
  -H 'Content-Type: application/json' \
  -H 'X-API-Key: relayrun-local-api-key' \
  -d '{
    "name": "Order received",
    "steps": [
      {"action_type": "log", "config": {"message": "New order"}}
    ]
  }'
```

The response contains `webhook_token`. Send an event using it:

```sh
curl -X POST http://127.0.0.1:8000/hooks/WEBHOOK_TOKEN \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: order-123' \
  -d '{"order_id": 123}'
```

Repeated requests with the same workflow and idempotency key return the same
execution. Without the header, RelayRun uses a SHA-256 hash of the raw body.

For workflows configured with `webhook_secret`, send
`X-RelayRun-Signature: sha256=<hex HMAC-SHA256 of the raw body>`.

## Actions

Log action configuration:

```json
{"action_type": "log", "config": {"message": "Order received"}}
```

HTTP action configuration:

```json
{
  "action_type": "http_request",
  "config": {
    "url": "https://example.com/events",
    "method": "POST",
    "timeout_seconds": 10
  }
}
```

HTTP redirects are disabled, hostnames are resolved before requests, and
non-public network addresses are rejected to reduce SSRF risk. Sensitive
headers such as `Authorization` and `X-API-Key` are rejected when supplied
inline; use an encrypted integration credential instead. Successful HTTP
responses record the status code but not the response body.

Store external tokens through `POST /api/v1/credentials`; plaintext is returned
neither on creation nor listing. An HTTP action can reference it with
`credential_id`, plus optional `credential_header` and `credential_prefix`.
The default produces `Authorization: Bearer <decrypted value>` only in worker
memory.

## API endpoints

- `GET /health/live`
- `GET /health/ready`
- `GET /metrics` (requires `X-API-Key`)
- `POST|GET /api/v1/workflows`
- `GET|PUT|DELETE /api/v1/workflows/{id}`
- `POST /hooks/{webhook_token}`
- `GET /api/v1/executions`
- `GET /api/v1/executions/{id}`
- `POST|GET /api/v1/credentials`
- `POST /api/v1/api-keys`

Workflow updates require the current `version`; stale updates return `409`.
All `/api/v1` resources are scoped to the authenticated organisation.

## Delivery and retries

Dramatiq provides at-least-once delivery with exponential backoff. A
transactional PostgreSQL dispatch record is created with every execution. The
API publishes it after commit, and a periodic outbox sweep retries any dispatch
left pending by a Redis failure or process interruption. A worker can
perform an external side effect and crash before recording success, so exactly
once is impossible without cooperation from the external system. HTTP targets
should support their own idempotency key where possible. Permanently failing
steps enter `dead_letter` after the configured attempt limit.

See `docs/decisions/0002-use-postgresql-redis-and-at-least-once-jobs.md`.

## Frontend and Vercel

The Next.js application lives in `frontend/`. It uses an encrypted HttpOnly
session cookie and a strict same-origin proxy, so the RelayRun management API
key is never placed in local storage, client JavaScript, or a `NEXT_PUBLIC_*`
environment variable.

For Vercel, import this repository with Root Directory `frontend`, then set the
server-only variables `RELAYRUN_API_URL` and `SESSION_SECRET`. Detailed local
and deployment instructions are in `frontend/README.md`; the security decision
is recorded in `docs/decisions/0004-use-a-server-side-frontend-session.md`.

## Verification

```sh
uv run pytest
uv run ruff check .
uv run mypy src tests
uv run alembic check
git diff --check
```

Run the basic load probe against a running API:

```sh
uv run python scripts/load_test.py --requests 100 --concurrency 10
```

## Current limitations

- HTTP actions intentionally do not follow redirects. DNS rebinding protection
  should be strengthened with network-level egress controls in production.
- The frontend provides step attempts, outputs, and errors from the execution
  detail endpoint. Event payload inspection remains intentionally excluded from
  logs and list responses.

See [SECURITY.md](SECURITY.md) for the security model, reporting guidance, and
the checks expected before a release.
