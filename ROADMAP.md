# RelayRun Roadmap

RelayRun is developed through small milestones. A milestone is complete only
after its behavior is documented and its relevant tests and quality checks
pass.

## 1. Project foundation — Complete

- [x] Configure Python 3.12+ project metadata and dependencies with uv.
- [x] Create the minimal FastAPI application.
- [x] Add `GET /health/live`.
- [x] Test the liveness API contract.
- [x] Configure Pytest, Ruff, and MyPy.
- [x] Document setup, execution, and verification commands.

## 2. Application configuration — Complete

- [x] Load typed settings from environment variables.
- [x] Define safe development defaults.
- [x] Reject invalid environment values during application creation.
- [x] Inject settings through a testable application factory.
- [x] Test defaults, environment overrides, validation, and factory behavior.

Required production-only settings will be introduced when their consumers
exist, beginning with the database URL in the next milestone.

## 3. Database foundation — Next

- [ ] Run PostgreSQL locally with Docker Compose.
- [ ] Configure SQLAlchemy 2.x sessions and connection pooling.
- [ ] Add Alembic migrations.
- [ ] Add a database-aware readiness endpoint.

## 4. Workflow CRUD

- [ ] Introduce the minimal workflow data model.
- [ ] Create, read, update, and delete workflows through REST APIs.
- [ ] Add request validation and consistent API errors.
- [ ] Make transaction boundaries explicit.

## 5. Webhook ingestion

- [ ] Give workflows unique webhook identifiers.
- [ ] Validate and store incoming JSON events.
- [ ] Create workflow execution records.
- [ ] Execute a log-message action synchronously as an initial learning step.

## 6. Background execution

- [ ] Add Redis and a background worker.
- [ ] Move action execution outside the API request.
- [ ] Track pending, running, succeeded, and failed states.
- [ ] Handle worker failure and graceful shutdown.

## 7. Reliability

- [ ] Add bounded retries with exponential backoff.
- [ ] Store errors and introduce a dead-letter state.
- [ ] Prevent duplicate webhook processing with idempotency keys.
- [ ] Make retryable actions safe under at-least-once delivery.

## 8. Integration architecture

- [ ] Define the common action executor interface.
- [ ] Add an action registry.
- [ ] Implement log-message and generic HTTP-request actions.

## 9. Security and multi-tenancy

- [ ] Add users, organisations, authentication, and API keys.
- [ ] Enforce tenant-level data isolation.
- [ ] Store integration credentials securely.
- [ ] Add webhook signatures, request limits, and SSRF protection.

## 10. Observability and production testing

- [ ] Add structured logs and correlation identifiers.
- [ ] Add request, latency, and workflow-failure metrics.
- [ ] Expand unit, API, integration, worker, and failure-scenario tests.
- [ ] Add basic load testing.
