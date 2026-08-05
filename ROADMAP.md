# RelayRun Roadmap

## MVP — Complete

- [x] FastAPI foundation, typed settings, health checks, and quality tooling.
- [x] PostgreSQL, SQLAlchemy sessions/pooling, Alembic, and readiness checks.
- [x] Tenant-scoped workflow CRUD with validation and optimistic locking.
- [x] Durable webhook ingestion, signatures, idempotency, and execution records.
- [x] Redis/Dramatiq background execution and graceful worker shutdown.
- [x] Exponential-backoff retries, attempt history, and dead-letter state.
- [x] Extensible action protocol/registry with log and HTTP actions.
- [x] Users, organisations, API keys, and tenant-level isolation.
- [x] Encrypted integration credentials, request limits, and SSRF controls.
- [x] Structured logs, request IDs, Prometheus metrics, and failure visibility.
- [x] Unit, API, worker, failure-boundary, migration, and basic load tests.
- [x] Docker Compose stack for API, worker, PostgreSQL, Redis, and migrations.
- [x] Dependency, static-analysis, secret-hygiene, and data-leak release checks.
- [x] Render hobby Blueprint and GitHub backend CI.
- [x] Vercel-ready frontend for workflows, executions, credentials, and keys.
- [x] Encrypted HttpOnly frontend sessions and an allowlisted server proxy.
- [x] Redis-backed distributed webhook rate limiting.
- [x] PostgreSQL execution outbox with automatic broker-failure recovery.
- [x] Tenant-scoped execution detail and step-attempt inspection UI.

## Production hardening — Future

- [ ] Add network-layer egress policy and DNS pinning for HTTP actions.
- [ ] Integrate a managed secret store and encryption-key rotation.
- [ ] Add OpenTelemetry tracing and alerting dashboards.
- [ ] Add Slack, email, and GitHub integrations.
