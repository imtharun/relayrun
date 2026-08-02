# RelayRun

RelayRun is a workflow automation platform built as a learning project for
production Python backend engineering. It will receive events through webhooks,
store them, and execute configured actions reliably.

The project is being developed incrementally. The current version provides a
minimal FastAPI application, typed environment-based configuration, and a
liveness endpoint.

## Requirements

- Python 3.12 or newer
- [uv](https://docs.astral.sh/uv/)

PostgreSQL and Redis are not required yet. They will be introduced in later
milestones.

## Setup

Install the application and development dependencies:

```sh
uv sync
```

## Run the API

Start the development server:

```sh
uv run uvicorn relayrun.main:app --reload --app-dir src
```

The API is available at `http://127.0.0.1:8000`. FastAPI's interactive API
documentation is available at `http://127.0.0.1:8000/docs`.

## Configuration

RelayRun reads typed settings from environment variables prefixed with
`RELAYRUN_`.

| Variable | Default | Allowed values |
| --- | --- | --- |
| `RELAYRUN_APP_NAME` | `RelayRun` | Any string |
| `RELAYRUN_ENVIRONMENT` | `development` | `development`, `test`, `production` |
| `RELAYRUN_DEBUG` | `false` | Boolean value |

For example:

```sh
RELAYRUN_APP_NAME="Local RelayRun" RELAYRUN_DEBUG=true \
  uv run uvicorn relayrun.main:app --reload --app-dir src
```

Invalid values are rejected when the application is created. Secrets and
database settings have not been introduced yet.

## Current API

### Liveness

```http
GET /health/live
```

Successful response:

```json
{
  "status": "ok"
}
```

The liveness endpoint checks only whether the API process can serve requests.
It intentionally does not query external dependencies such as PostgreSQL or
Redis.

## Quality checks

Run the automated test suite:

```sh
uv run pytest
```

Run linting and static type checking:

```sh
uv run ruff check .
uv run mypy src
```

## Project status

See [ROADMAP.md](ROADMAP.md) for completed work and upcoming milestones.
Architectural decisions are recorded in [docs/decisions](docs/decisions).
