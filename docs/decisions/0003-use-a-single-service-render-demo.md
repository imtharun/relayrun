# ADR 0003: Use a single-service Render demo topology

- Status: Accepted for the portfolio deployment
- Date: 2026-08-05

## Context

RelayRun normally needs an always-on API and background worker. Render offers a
free web service but does not offer free background workers. Paying for a worker
is unnecessary for a low-traffic resume demonstration, while omitting the
worker would leave the core workflow behavior broken.

## Decision

The hobby Blueprint runs Uvicorn and Dramatiq in one free web instance using a
small Python process supervisor. PostgreSQL remains the source of truth and
Render Key Value remains the broker. Both processes receive termination signals
and are restarted together when the web instance wakes or redeploys.

## Consequences

- A reviewer can exercise webhook-to-worker behavior without a paid worker.
- API and worker share CPU and memory, so this does not model independent
  scaling or failure isolation.
- The service can cold-start after inactivity and the free database expires.
  The free broker can lose queued messages after a restart, but pending
  PostgreSQL outbox dispatches are automatically republished.
- A production deployment must use separate API and worker services for
  independent scaling and failure isolation.
