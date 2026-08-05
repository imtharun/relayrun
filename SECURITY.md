# RelayRun Security

## Supported version

RelayRun is currently a portfolio-stage project. Security fixes are applied to
the latest commit on the default branch.

## Reporting a vulnerability

Do not open a public issue containing credentials, exploit payloads, or private
data. Use GitHub's private vulnerability reporting feature for this repository.
Include the affected endpoint, reproduction steps, impact, and any suggested
mitigation. Do not test against deployments or data you do not own.

## Current controls

- Production startup rejects the documented development API and encryption
  keys.
- API keys are stored as hashes; integration credentials and webhook secrets
  are encrypted at rest.
- Tenant-owned records are filtered by organisation.
- Webhook signatures use HMAC-SHA256 and constant-time comparison.
- Request size, distributed Redis rate, retry, and attempt limits are bounded.
- HTTP actions reject private-network destinations, credentials embedded in
  URLs, redirects, and inline sensitive headers.
- Validation responses omit rejected input, webhook payloads are excluded from
  logs, and HTTP response bodies are not persisted.
- Metrics and management APIs require an API key.
- The frontend encrypts API keys into HttpOnly, Secure, SameSite cookies and
  proxies only an explicit allowlist of management routes.
- Frontend mutation routes validate their request origin and responses set CSP,
  anti-framing, MIME-sniffing, referrer, permissions, and HSTS headers.

## Known boundaries

Application-level DNS checks do not replace network egress policy or DNS
pinning. The current rate limiter is process-local and must become Redis-backed
before the API is scaled horizontally. Rotate production secrets through the
hosting provider; never place them in source control or `NEXT_PUBLIC_*`
variables.

Frontend secrets are server-only Vercel environment variables. In particular,
`SESSION_SECRET` and management API keys must never use the `NEXT_PUBLIC_`
prefix, which would embed them in browser JavaScript.

## Release checks

Run these checks before publishing:

```sh
uv run ruff check .
uv run mypy src tests
uv run pytest
uvx bandit -r src/relayrun
uvx pip-audit --path .venv/lib/python3.12/site-packages --skip-editable
git diff --check
```

For the frontend, also run `pnpm lint`, `pnpm typecheck`, `pnpm test`,
`pnpm build`, and `pnpm audit --audit-level high` from `frontend/`.

Also review tracked filenames and changed lines for environment files, private
keys, tokens, and production credentials.
