# RelayRun frontend

The RelayRun control room is a Next.js 16 App Router application intended for
Vercel. It manages workflows, execution history, encrypted credentials, and API
keys through a same-origin backend-for-frontend proxy.

## Local development

Copy `.env.example` to `.env.local` and replace `SESSION_SECRET` with at least
32 random characters. Start the RelayRun API first, then run:

```sh
pnpm install --frozen-lockfile
pnpm dev
```

Open `http://localhost:3000` and connect with the local or deployed RelayRun
management API key.

## Security model

The browser sends the management key once to `/api/session`. The Next.js server
verifies it, encrypts it with AES-256-GCM, and stores only the ciphertext in an
HttpOnly, Secure, SameSite cookie. Browser JavaScript calls an allowlisted
same-origin proxy; the server decrypts the key and attaches it to the backend
request. Mutation routes also verify the request origin.

Never use a `NEXT_PUBLIC_*` variable for `SESSION_SECRET`, a RelayRun API key,
or another credential.

## Verification

```sh
pnpm lint
pnpm typecheck
pnpm test
pnpm build
pnpm audit --audit-level high
```

## Vercel

Import the RelayRun GitHub repository, set the project Root Directory to
`frontend`, and configure these server-only environment variables for Preview
and Production:

- `RELAYRUN_API_URL`: the HTTPS Render service origin.
- `SESSION_SECRET`: a randomly generated value with at least 32 characters.

Vercel detects Next.js automatically, so no provider-specific build file is
required.
