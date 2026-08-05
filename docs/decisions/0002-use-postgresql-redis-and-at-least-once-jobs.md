# Use PostgreSQL, Redis, and at-least-once jobs

## Status

Accepted — 2026-08-05

## Decision

RelayRun stores workflows, events, and execution history in PostgreSQL through
synchronous SQLAlchemy sessions. Dramatiq publishes execution IDs to Redis and
workers load authoritative state from PostgreSQL before running actions.

Webhook ingestion commits the incoming event, pending execution, and an outbox
dispatch record in one PostgreSQL transaction before publishing the job. If
Redis is unavailable, the API returns `503` while the dispatch remains pending.
An API lifespan task periodically republishes pending dispatches and records the
publication attempt, making broker outages recoverable without client retries.

Jobs use bounded exponential-backoff retries. Step attempts are recorded, and
a step enters `dead_letter` after the configured maximum. Completed steps are
skipped when a job is delivered again.

## Consequences

- Delivery is **at least once**: a worker can complete an external side effect
  and crash before recording success, causing the action to run again.
- Exactly-once delivery is not promised because RelayRun cannot atomically
  commit its database transaction with an arbitrary external HTTP service.
- Integrations should accept idempotency keys whenever possible.
- PostgreSQL remains the source of truth; Redis is a delivery mechanism, not
  durable execution history.
- A crash after queue publication but before marking the dispatch published can
  publish the same execution twice. This is an intentional at-least-once edge,
  so action implementations still need idempotency.
- Synchronous sessions keep transaction boundaries compatible with Dramatiq
  workers and FastAPI threadpool route handlers. Async SQLAlchemy can be
  introduced later if measured database concurrency requires it.
