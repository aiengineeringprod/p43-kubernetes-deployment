# ADR 0003: The UI proxy holds the operator key, with the risk recorded

## Status
Accepted for a local learning deployment. Not for production.

## Context
The browser UI needs to call the API. Putting a key in the browser exposes it. Asking the user to type a key on every
visit makes the demo and the screenshots brittle. Per-user identity (OIDC) is outside this PRD's scope.

## Decision
nginx (Compose and Kubernetes) and the Vite dev proxy add `X-API-Key` from `UI_API_KEY` to `/api` requests. The key is a
runtime environment value and is not in the image or the repository.

## Consequences
- Any visitor of the UI acts as the operator. This is residual risk R1 in `docs/threat-model.md`.
- The fix is a per-user backend-for-frontend with OIDC, which replaces the single key with a session per user.
