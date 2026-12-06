# Verification

## Current committed-checkout reproduction (2026-12-06)

The packaging correction is now committed. The
[fresh local committed clone](../../../quality/clean-checkout-checks/20261206T080743Z-fd5442/p43/results.json)
passed **98 backend, 17 frontend and 3 browser tests**, with zero skips.
The clone matched the release fingerprint and stayed clean after execution.
The three documentation checks ran against included README/screenshot assets;
owned Compose resources and the temporary checkout were removed. No live
Kubernetes/AKS, remote fetch, hosted Actions or hermetic build is established.
The blocked attempts below are retained as historical evidence.

## Packaging correction and committed-checkout gate (2026-12-06)

The [committed-clone attempt](../../../quality/clean-checkout-checks/20261206T073952Z-efda9f/p43/results.json)
ran 95 backend tests but skipped all three documentation checks: its test image
omitted the repository README and screenshots. The zero-skip gate rejected this
attempt rather than claiming clean-checkout reproduction.

The corrected root-context image preserves `/app/backend`, `/app/deploy`,
`/app/README.md` and `/app/docs/screenshots`. Documentation is included only in
the test stage, and missing assets now fail explicitly instead of skipping.
The root build ignore excludes environment files, Git metadata and local caches.
The [working-tree fixture rerun](../../../quality/ci-checks/20261206T075654Z/results.json)
passed **98 backend, 17 frontend and 3 browser tests**, with zero skips, matching
source fingerprints, runtime readiness, UI-proxied OpenAPI/Swagger and successful
owned cleanup. The 10 existing README-linked captures are retained; this rerun's
browser specs do not generate new screenshots.

The [earlier follow-up committed-source check](../../../quality/clean-checkout-checks/20261206T080014Z-548f2b/p43/results.json)
failed because HEAD did not yet contain the correction. The commit prerequisite
was subsequently satisfied, and the current reproduction above passes. No
project commit or push was made by this verifier. Existing databases and volumes
were not changed.

## Historical environment and results

This file records what was run, where, and what the result was. Anything not listed under "Results" was not verified.

## Environment

| Item | Value |
|---|---|
| Host | macOS (Darwin), arm64, local laptop |
| Python | 3.11 venv in the scratch folder (outside the project) |
| Node | 26.x with npm; Playwright 1.65 Chromium from the local cache |
| PostgreSQL | Native PostgreSQL 17 on `127.0.0.1:55467`, databases `p43` and `p43_test` (TCP only) |
| API | Uvicorn, one worker, native on `127.0.0.1:8243` |
| UI | `vite build` then `vite preview` on `127.0.0.1:5243`, proxying `/api` to 8243 with the UI key |
| Docker | `docker info` did not respond (exit 1). The engine was **not** restarted. Compose was **not** run. |
| Vitest | Run from a colon-free mirror in the scratch folder. The workspace path contains a colon, which breaks jsdom suites. |
| Azure | Not reachable. Fixture mode only. Live Azure **not verified**. |

## Results

| Check | Command (summary) | Result |
|---|---|---|
| Backend, all suites | `pytest` with `TEST_DATABASE_URL` on `p43_test` | **98 passed**, 0 failed |
| Backend, unit | `pytest tests/unit` | 58 passed (includes 3 README and screenshot checks in `test_docs.py`, and the manifest tests) |
| Backend, integration | `pytest tests/integration` | 29 passed |
| Backend, adversarial | `pytest tests/adversarial` | 11 passed |
| Backend without a database | `pytest` with no `TEST_DATABASE_URL` | 58 passed, 40 skipped with a reason |
| Lint | `ruff check app tests` | All checks passed |
| Frontend type check | `tsc --noEmit` | Passed |
| Frontend unit tests | Vitest, from the colon-free mirror | **17 passed**, 0 failed (3 files: knowledge data, logic, quiz) |
| Frontend build | `npm run build` (tsc then vite build) | Passed |
| End-to-end | Playwright `test`, 3 specs against the running UI | **3 passed** |
| Screenshots | `node scripts/screenshots.mjs` | **10 captured** in `docs/screenshots/` |
| OpenAPI export | `GET /openapi.json` from the running API, saved to `api/openapi.json` | 11 paths, 13 operations |
| Load (local) | `eval/bench.py`, 300 plans then 300 topology reads, concurrency 8 | Plan create: p50 16.2 ms, p95 54.7 ms, p99 88.9 ms, 0 failures. Topology read: p50 106 ms, p95 131 ms, p99 140 ms, 0 failures. Results in `eval/results.json`. |
| Manifest schema and policy check | Python check (`app/manifests.py`) through the backend tests | Passes on `deploy/kubernetes`. Checks run: one kind per file, apiVersion, required fields, probes, limits, non-root, read-only root, no secret values, default-deny NetworkPolicy. |
| Compose file | Parsed as YAML with PyYAML | Parses. Six services. **`docker compose config` not run.** |
| Kubernetes client dry-run | `kubectl apply --dry-run=client --validate=false` | **Could not validate.** Discovery needs a reachable API server. The default kubeconfig's server answered with an auth challenge, and an empty kubeconfig had no server to reach. Client dry-run creates nothing; no resources were created. |

## Acceptance criteria to tests (PRD section 12)

| Criterion | Evidence | Status |
|---|---|---|
| Setup and execution from a clean checkout using documented commands | README native run was executed by hand: `make_env.py`, API on 8243, UI on 5243. The Compose path is documented but not run. `docs/verification.md` (this file). | **Partial.** Native path verified by hand. Compose not run. |
| API contracts and configuration are versioned | `test_openapi_has_summaries_tags_and_examples`; `test_schema_version_must_be_v1`; `test_valid_auth_keys_parse_to_principals`; routes under `/api/v1`; `policy_version` on every plan. | Verified |
| At least 10 positive, negative and boundary test cases | Positive: `test_valid_plan_is_allowed_and_recorded`, `test_clean_rollout_is_applied`, `test_valid_spec_is_accepted`. Negative: `test_unpinned_image_is_denied_with_a_violation`, `test_missing_key_is_401...`, `test_tenant_in_body_is_refused...`, `test_denied_plan_cannot_roll_out`. Boundary: `test_deadline_boundaries` (99, 100, 30000, 30001), `test_replicas_at_max_is_allowed_and_one_above_is_refused`, `test_pdb_must_leave_one_pod_drainable_boundary`, `test_production_needs_two_replicas_boundary`. | Verified (more than 10) |
| Authorization and tenant isolation tests pass | `test_reader_key_cannot_plan_and_gets_403`, `test_other_tenant_cannot_read_a_plan`, `test_other_tenant_cannot_roll_out_a_plan`, `test_tenant_header_spoofing_is_ignored`, `test_cross_tenant_rollout_cannot_touch_another_tenants_plan`, `test_unknown_key_is_401`, `test_missing_key_is_401_with_error_envelope`, `test_plan_is_readable_and_listed_for_its_own_tenant`. | Verified |
| Timeout, retry and unknown-outcome behaviour is demonstrated | `test_deadline_before_write_fails_without_changing_state` (API and unit), `test_lost_acknowledgement_is_unknown_and_not_retried` (API and unit), `test_transient_read_errors_are_absorbed_by_bounded_retries` (3 read attempts), `test_transient_reads_fail_when_retries_are_exhausted`, `test_write_progress_flag_is_set_before_a_hang`. Screenshot `planner-rollout-unknown.png`. | Verified (fixture) |
| Traces and operational metrics are queryable | `test_traces_and_metrics_are_queryable_for_ops` (spans include `policy.evaluate`; `/metrics` has `p43_plans_total`; reader gets 403). Screenshot `traces-metrics.png`. | Verified |
| README includes architecture, local run, test, security and troubleshooting steps | `test_readme_names_every_required_section`; README sections *Architecture*, *Local run*, *Tests*, *Security*, *Troubleshooting*. | Verified by test |
| Known limitations and deferred production controls are documented | README *Known limitations*; `docs/threat-model.md` residual risks R1 to R6; ADRs. | Verified by test |

## Functional requirements (PRD section 5)

| Requirement | Evidence |
|---|---|
| 1. Validated request with tenant, caller, purpose, correlation | Contracts with forbidden extra fields; tenant from key; `test_tenant_in_body...`; `test_schema_version_must_be_v1`. |
| 2. Execute through explicit versioned contracts | `/api/v1` routes; `RolloutView`, `PlanView` models; OpenAPI export. |
| 3. Validate model or external proposals before use | Policy gate before persistence; `test_prompt_injection_in_purpose_cannot_override_policy`; `test_inline_secret_is_denied...`. |
| 4. Deadlines, budgets, retry limits, cancellation | `deadline_ms` bounded 100 to 30000; `test_deadline_boundaries`; `asyncio.wait_for` cancels the write; `READ_RETRIES` bound. |
| 5. Persist state for idempotency, recovery and audit | `test_idempotent_replay_returns_the_same_plan`; `test_rollout_replay_with_the_same_key...`; `test_reconciliation_lists_attempts_for_the_plan`; `test_plan_and_rollout_write_hashed_audit_rows`. |
| 6. Structured result with status, evidence, error codes | `RolloutView` with `outcome`, `error_code`, `read_attempts`, `wrote`; error envelope in every failure. |
| 7. Health, readiness and operational metrics | `test_liveness_and_readiness_probes_answer_without_a_key`; `/metrics`. |
| 8. Deterministic fixtures and replayable scenarios | `FixtureCluster` scenarios; `fixture_scenario` on rollouts; `eval/bench.py`. |

## Kubernetes manifest checks

| Requirement | Evidence |
|---|---|
| Deployments, Services, Ingress, ConfigMap, Secret reference (no values), HPA, PDB, NetworkPolicy, probes, Helm chart | Files in `deploy/kubernetes` and `deploy/helm/p43-agent-platform`. |
| Probes present | `test_every_container_has_readiness_and_liveness_probes`; checker `PROBE_MISSING`. |
| No inline secrets | `test_no_inline_secret_values_anywhere_in_the_manifests`; `test_checker_catches_an_inline_secret_injected_into_a_copy`. |
| Resource limits set | `test_every_container_sets_cpu_and_memory_limits`. |
| NetworkPolicy default-deny | `test_network_policy_is_default_deny_for_ingress_and_egress`; `test_checker_catches_missing_default_deny`. |
| Helm chart carries the same kinds and no values | `test_helm_chart_declares_the_required_kinds_and_no_secret_values`. |
| One file per manifest kind | `test_each_file_holds_exactly_one_kind`. |
| Topology is labelled as a diagram of the manifests | `test_topology_is_derived_from_manifests_and_says_so`; UI banner; screenshot `cluster-topology.png`. |

## Not verified

- **Docker Compose was not run.** `docker info` did not respond, so `docker compose config` and `docker compose up --build -d` were not executed. The Docker images were not built, and `/health/ready` was checked only on the native API.
- **kubeconform was not run** (not installed).
- **Helm was not linted or rendered** (not installed). The chart is checked only as text by the backend tests.
- **kubectl client dry-run could not validate offline** (it needs a reachable API server for discovery).
- **A live Kubernetes cluster was not used.** The cluster adapter is an in-memory fixture. No rollout changed a real cluster.
- **Azure was not verified.** AKS, ACR, PostgreSQL and Key Vault were not deployed. `deploy/azure/main.bicep` was not compiled (the Bicep CLI is not installed).
- **No real Azure OpenAI calls** (this project does not use an LLM).
- **Performance numbers are local only** (one laptop, one API worker, native PostgreSQL 17). They are not a capacity claim.
- **Browser coverage** is Chromium only (from the Playwright cache).
- **Not tested:** per-user authentication, rate limiting, live OpenTelemetry export, database migrations.
