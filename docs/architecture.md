# Architecture

## Components

| Component | Where | Role |
|---|---|---|
| UI | `frontend/` (nginx serves the build) | Planner, topology, scaling simulator, traces, Knowledge Base, quiz, API Explorer. |
| API | `backend/app/` (FastAPI, one Uvicorn worker) | Plans, rollouts, HPA simulation, topology and manifest checks, source reader, traces, metrics. |
| Policy | `app/policy.py` | Deterministic rules over the validated spec. No model is involved. |
| Scaling | `app/scaling.py` | HPA formula with a 10 percent tolerance band and a scale-down stabilisation window. |
| Services | `app/services.py` | Use cases: tenant-scoped plans, idempotent rollouts, bounded reads, single write, audit events. |
| Cluster adapter | `app/cluster.py` | Boundary to Kubernetes. Only the in-memory fixture is implemented. |
| Manifests | `app/manifests.py`, `app/topology.py` | Offline checks and the topology model, both read from `deploy/kubernetes`. |
| Store | `app/db.py` | PostgreSQL tables: `deployment_plans`, `rollout_attempts`, `audit_events`. |
| Deploy | `deploy/kubernetes`, `deploy/helm`, `deploy/azure` | The platform's own runtime description. |

## Request paths

**Plan.** `POST /api/v1/deployments/plans` → authenticate (`X-API-Key`) → scope `deployments.write` → validate the
contract (unknown fields refused) → `policy.evaluate` → persist plan, violations and an audit row in one transaction →
201 with the decision. An `Idempotency-Key` with the same body returns the stored plan; with a different body it is a 409.

**Rollout.** `POST /api/v1/deployments/plans/{id}/rollouts` → scope `deployments.apply` → `Idempotency-Key` required →
the plan must belong to the caller's tenant (else 404) and be allowed (else 409 `PLAN_DENIED`) → the adapter runs under
one deadline from the spec:

1. Read current state. A transient read error is retried up to `READ_RETRIES` times.
2. Write once. A write is never retried.
3. Classify the outcome:
   - Deadline before any write → `failed`, `DEPENDENCY_TIMEOUT`, `wrote: false`.
   - Write landed, acknowledgement missed the deadline → `unknown`, `UNKNOWN_REMOTE_OUTCOME`, `wrote: true`.
   - Reads exhausted before a write → `failed`, `DEPENDENCY_UNAVAILABLE`.
   - Otherwise → `applied`.
4. Persist the attempt and an audit row. Reconciliation lists attempts per plan.

**Topology and checks.** Both read `MANIFEST_DIR`, parse every YAML document, and return a model. No cluster is contacted.

## Observability

- Spans: `policy.evaluate`, `persistence.commit`, `rollout.read_state`, `rollout.write`, each with non-secret attributes.
- Metrics at `/metrics`: `p43_plans_total{decision}`, `p43_policy_violations_total{code}`, `p43_rollouts_total{outcome}`,
  `p43_cluster_read_retries_total`, `p43_request_seconds{route,status}`.
- Logs: the request ID is returned in `x-request-id` and in every error envelope. Caller identities are stored only as a 16-character hash in audit events.

## Deployment shape

```
Ingress (only the UI host)
  -> Service agent-ui :8080 -> Deployment agent-ui (nginx, 2 replicas, PDB minAvailable 1)
       -> Service agent-api :8000 -> Deployment agent-api (2 to 6 replicas by HPA, PDB minAvailable 1)
            -> PostgreSQL (private endpoint, egress allowed by CIDR)
NetworkPolicy: default-deny ingress and egress; allow ingress-nginx -> UI; UI -> API; API -> DB; DNS.
```

## Known structure limits

- The adapter is a fixture. Nothing in the write path reaches a real API server.
- The topology is derived on every request. It is cheap to cache; that is deferred.
- The API creates its schema at start-up. Migrations are deferred.
