# 0001: Use a modular monolith

- Status: Accepted
- Date: 2026-08-02

## Context

RelayRun will eventually contain HTTP APIs, database access, background jobs,
and integration-specific action executors. Splitting these responsibilities
into independently deployed services now would add network boundaries,
deployment coordination, and distributed failure modes before the core
workflow behavior exists.

## Decision

Build RelayRun as a modular monolith. Keep API, business logic, persistence,
worker, and integration code in one codebase while maintaining clear internal
module boundaries.

Create modules only when a milestone gives them a concrete responsibility.

## Consequences

- Local development, testing, and deployment remain simple.
- Transactions and refactoring can initially stay within one application.
- Internal boundaries still allow a component to be extracted later if scale
  or operational requirements justify it.
- The codebase must avoid letting route handlers or the workflow engine absorb
  persistence and integration-specific logic.
