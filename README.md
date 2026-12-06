# P43: Kubernetes deployment for the agent platform

An agent platform API that plans deployments against a deterministic policy, simulates autoscaling, and rolls out
through a cluster adapter with deadlines, bounded retries and explicit unknown outcomes. The Kubernetes manifests
in `deploy/kubernetes` run it with probes, limits, an HPA, a PodDisruptionBudget, a default-deny NetworkPolicy and
secret references. The UI draws the manifests as an animated topology.

## Run it with Docker Compose (primary path)

```bash
cp .env.example .env            # or: python3 scripts/make_env.py   (generates local fixture keys)
docker compose up --build -d
curl -s http://127.0.0.1:8243/health/ready
open http://127.0.0.1:5243      # the UI; the API docs are at http://127.0.0.1:8243/docs
```

Compose publishes the UI on `127.0.0.1:5243` and the API on `127.0.0.1:8243`. PostgreSQL stays inside Compose.
Run the test profile with `docker compose --profile test run --rm tests`.

The root-context backend image preserves repository-relative paths. Its test
stage includes the README, screenshots and deployment files, so documentation
checks run rather than skip. Environment files and local caches are excluded
from the build context; documentation assets are not copied into the runtime.

> **Verification status:** fresh Compose configuration, image builds, backend and UI
> tests, readiness, HTTP and browser checks are recorded in the
> [portfolio registry](../project-status.json). The original native-only run remains
> historical evidence in [docs/verification.md](docs/verification.md).
> Passing the Compose fixture does not verify a live Kubernetes cluster or AKS.

## Screenshots

| Screen | What it shows |
|---|---|
| ![Planner, allowed](docs/screenshots/planner-allowed.png) | A workload spec that passes every policy rule. |
| ![Planner, rollout unknown](docs/screenshots/planner-rollout-unknown.png) | A write that landed with a lost acknowledgement, reported as `unknown`. |
| ![Planner, denied](docs/screenshots/planner-denied-inline-secret.png) | A literal value on a secret-like name, refused by policy. |
| ![Cluster topology](docs/screenshots/cluster-topology.png) | The animated topology, labelled as a diagram of the manifests, not a live cluster. |
| ![Scaling simulator](docs/screenshots/scaling-simulator.png) | HPA decisions over a CPU series, with the stabilisation window. |
| ![Traces and metrics](docs/screenshots/traces-metrics.png) | Recent spans and Prometheus counters. |
| ![About this project](docs/screenshots/about-project.png) | Knowledge Base: about the project. |
| ![Code explained](docs/screenshots/code-explained.png) | Knowledge Base: allowlisted source, read through the API. |
| ![Term glossary](docs/screenshots/term-glossary.png) | Knowledge Base: term glossary. |
| ![Check my understanding](docs/screenshots/check-my-understanding.png) | Four tracks, seven questions each, with scoring and reset. |

## Architecture

```
browser -> UI (nginx, :5243) --/api--> API (FastAPI, :8243) --> PostgreSQL
                 |  adds X-API-Key            |  policy gate, idempotent plans and rollouts
                 |                            |  cluster adapter (fixture)  -- live adapter deferred
                 +-- static UI               +-- deploy/kubernetes (read-only, topology and checks)
```

- **API** (`backend/app`): versioned routes under `/api/v1`, `X-API-Key` to tenant, caller and scopes, a
  deterministic policy, HPA simulation, the rollout service, an allowlisted source reader, Prometheus metrics and
  OpenTelemetry spans. See `docs/architecture.md`.
- **Kubernetes** (`deploy/kubernetes`): one file per kind. Helm equivalent in `deploy/helm/p43-agent-platform`.
  AKS path in `deploy/azure` (not verified live).
- **UI** (`frontend/`): React, Vite and TypeScript. Knowledge Base, Check My Understanding, API Explorer.
- **Decisions**: `docs/ADR/`. **Verification evidence**: `docs/verification.md`. **Threat model**: `docs/threat-model.md`.

## Local run (native, no Docker)

Requirements used here: Python 3.11, Node 22+, PostgreSQL 17 (a native cluster on `127.0.0.1:55467`).

```bash
python3 scripts/make_env.py
cd backend && python3 -m venv .venv && .venv/bin/pip install -e '.[test]' && cd ..
export DATABASE_URL=postgresql+asyncpg://p43@127.0.0.1:55467/p43
export AUTH_KEYS="$(python3 -c "print(open('.env').read().split('AUTH_KEYS=',1)[1].split(chr(10),1)[0])")"
(cd backend && .venv/bin/uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8243)

cd frontend && npm install
export P43_API_KEY="$(python3 -c "print(open('../.env').read().split('UI_API_KEY=',1)[1].split(chr(10),1)[0])")"
npm run build && node node_modules/vite/bin/vite.js preview --host 127.0.0.1 --port 5243
```

The API creates its tables at start-up. To make the schema by hand, use `deploy/init.sql`.

## Tests

```bash
# Backend: unit, integration (needs a database), adversarial
cd backend && TEST_DATABASE_URL=postgresql+asyncpg://p43@127.0.0.1:55467/p43_test .venv/bin/python -m pytest -q
# Frontend
cd frontend && npx tsc --noEmit    # or: node node_modules/typescript/bin/tsc --noEmit
cd frontend && node node_modules/vitest/vitest.mjs run   # run from a path without a colon, see docs/verification.md
# End-to-end and screenshots (UI on 5243, API on 8243)
cd frontend && node node_modules/@playwright/test/cli.js test
cd frontend && node scripts/screenshots.mjs
# Kubernetes manifests: the offline Python schema and policy check runs inside the backend tests
```

Database tests refuse to run unless the database name contains `p43_test`. Without `TEST_DATABASE_URL` they skip
with a reason, which is why the count of skipped tests is not zero on a machine without a database.

## Security

- **Authentication and scopes:** every route states its scope. The default is deny. Keys are compared in constant time.
- **Tenant isolation:** tenant comes from the key, never from the body or a header. Another tenant's plan or rollout returns 404.
- **Untrusted input:** request bodies forbid unknown fields. A plan's purpose is data, not an instruction; a prompt
  injection in it does not change the decision (covered by the adversarial tests).
- **Secrets:** Kubernetes Secret values are never in git. The manifests reference them with `secretKeyRef`. The
  policy refuses a literal value on a secret-like name. Logs and span attributes carry no values.
- **Network:** a default-deny NetworkPolicy with explicit allows. Only the UI is on the Ingress.
- **Least privilege in pods:** non-root, read-only root filesystem, all capabilities dropped, no service account token.
- **Known exposure:** the UI proxy adds the operator key, so any visitor of the UI acts with that key. See
  `docs/threat-model.md` (residual risk R1) before exposing the UI beyond a local machine.

## Troubleshooting

| Symptom | Check |
|---|---|
| `401 UNAUTHENTICATED` from the API | The key is missing or not in `AUTH_KEYS`. Re-run `scripts/make_env.py` on a fresh `.env`, then restart the API. |
| `/health/ready` returns 503 | PostgreSQL is not reachable at `DATABASE_URL`. Check the port (55467 natively, 5432 in Compose). |
| Plan denied with `IMAGE_NOT_PINNED` | Use `image@sha256:<64 hex>`. Tags are refused on purpose. |
| Rollout refused with `PLAN_DENIED` | Fix the violations and plan again. A denied plan cannot roll out. |
| Rollout `failed` with `DEPENDENCY_TIMEOUT` | Nothing was written. Retry with a new Idempotency-Key, or raise `deadline_ms` within policy. |
| Rollout `unknown` with `UNKNOWN_REMOTE_OUTCOME` | A write may have landed. Read `GET /api/v1/deployments/plans/{id}/rollouts` to reconcile; do not retry blindly. |
| Topology shows no pods | The manifest directory is missing or not mounted. Set `MANIFEST_DIR` to `deploy/kubernetes`. |
| Vitest fails with `document is not defined` | The jsdom environment is set in `vitest.config.ts`. Run from a path without a colon if Vite tooling breaks. |

## API

Swagger UI is at `/docs` and the raw spec at `/openapi.json`. The exported spec is in `api/openapi.json`. The UI's
**API Explorer** lists every operation from the live spec.

## Kubernetes deployment

- `deploy/kubernetes/`: Namespace, ServiceAccount, ConfigMap, Secret (declares keys, no values), Deployment (API and UI),
  Service, Ingress (UI only), HorizontalPodAutoscaler (2 to 6, 70 percent CPU), PodDisruptionBudget, NetworkPolicy.
- `deploy/helm/p43-agent-platform/`: the same resources as a Helm chart, with values for images, scaling and the ingress host.
- `deploy/azure/`: AKS, PostgreSQL Flexible Server and Key Vault in Bicep. Not compiled or deployed here.

Image references in the manifests are placeholders (`@sha256:000...`). Replace them with real digests before use.

## Known limitations

- **No live cluster.** The cluster adapter is an in-memory fixture. A Kubernetes client that applies manifests is deferred. The API cannot change a real cluster.
- **Compose is a local fixture release check,** not evidence of deployment to Kubernetes or AKS.
- **Helm not linted and kubeconform not run.** kubectl client dry-run needs a reachable API server for discovery, so it could not validate offline. The Python schema and policy check is the validator that ran.
- **Azure not verified.** The Bicep template is not compiled. AKS, ACR and PostgreSQL were not deployed.
- **Single shared operator key in the UI** (threat R1). Per-user authentication, such as OIDC, is deferred.
- **No rate limiting.** Deadlines and bounded retries exist, but per-client rate limits are deferred.
- **Topology is re-read per request.** Parsing the YAML on each call costs about 100 ms at p50 on the local run. Caching is deferred.
- **Load evidence is local.** `eval/results.json` came from one laptop, one API worker and native PostgreSQL 17.
  It is not a capacity claim.
- **Traces are in memory** and lost on restart. Export to an OpenTelemetry collector is deferred.
- The API creates its schema at start-up with `create_all`. Migrations (Alembic) are deferred.

## Bind mounts replaced by build-time copies

Docker Desktop cannot bind-mount from a path containing a colon, so these mounts were replaced by copying the content into the image at build time. Runtime paths are unchanged.

- `api`: `deploy/kubernetes` is baked into the runtime image at `/app/manifests` (`backend/Dockerfile`).
- `tests`: `deploy/` is baked into the test image at `/deploy` (`backend/Dockerfile` test stage).

After editing these files, rebuild with `docker compose build <service>`.

<!-- COMPOSE_CI:START -->
## Portable Compose CI

The [Compose CI workflow](.github/workflows/compose-ci.yml) runs on pull requests,
pushes to `main`/`master`, and manual dispatch. It builds images, executes backend
and frontend tests, starts a fresh fixture stack, and checks readiness, OpenAPI
and Swagger through the UI proxy.
This reference project also runs Playwright scenarios; install frontend dependencies and Chromium before running locally.

Run the same checks from this project directory:

```bash
python3 .github/scripts/compose_ci.py --project-id p43 --browser
```

CI generates temporary credentials from `.env.example`; it does not read or
overwrite your `.env`. It removes only its own temporary Compose stack and volumes.
Safe summaries, redacted logs and available browser screenshots are written to
`ci-artifacts/` (git-ignored). No Azure credentials or paid model calls are required.

Workflow presence/configuration validation is not a hosted CI success claim,
live Azure verification or production certification.
<!-- COMPOSE_CI:END -->
