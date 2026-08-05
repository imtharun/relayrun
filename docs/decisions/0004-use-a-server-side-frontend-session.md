# ADR 0004: Use a server-side frontend session

- Status: Accepted
- Date: 2026-08-05

## Context

RelayRun authenticates management APIs with a bearer-style API key. Embedding
that key in the frontend bundle or keeping it in local storage would expose it
to browser extensions, injected scripts, and anyone inspecting build output.
Calling Render directly would also require broader CORS configuration.

## Decision

The Next.js application acts as a narrow backend for the frontend. A user sends
the key once to a same-origin session route. After backend verification, the
server encrypts it with AES-256-GCM and places the ciphertext in an HttpOnly,
Secure, SameSite cookie for eight hours. An allowlisted proxy decrypts it only
on the server and forwards it to specific RelayRun management endpoints.
State-changing proxy calls must have the expected origin.

## Consequences

- API keys never enter client JavaScript, local storage, or public environment
  variables.
- Vercel needs a strong, server-only `SESSION_SECRET`; rotating it invalidates
  existing sessions.
- The proxy adds one network hop and must be updated when management endpoints
  are added.
- API keys remain the underlying authentication mechanism. A future end-user
  product should add short-lived user sessions and explicit authorization roles.
