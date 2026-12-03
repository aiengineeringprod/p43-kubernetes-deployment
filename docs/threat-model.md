# Threat model (STRIDE)

Scope: the P43 API, the UI proxy, the PostgreSQL store, the manifests, and the fixture cluster adapter.
Assets: deployment plans and their policy evidence, rollout attempts, audit events, API keys, Secret references.
Trust boundary: the browser and any API client are untrusted. The request body, the purpose text and the metric series are
data. The manifests are trusted input from the repository.

| Threat | STRIDE | Control | Evidence |
|---|---|---|---|
| Forged or missing API key | Spoofing | `X-API-Key` checked in constant time; unknown or missing key is 401. | `test_missing_key_is_401...`, `test_unknown_key_is_401` |
| Tenant from body or header | Spoofing, elevation | Tenant from the key only; body fields forbidden; `X-Tenant-Id` ignored. | `test_tenant_in_body_is_refused...`, `test_tenant_header_spoofing_is_ignored` |
| Editing a stored plan or rollout | Tampering | Plans and attempts are append-only in the API; no update route exists. Request hashes back the idempotency check. | `test_same_key_with_a_different_body_is_a_conflict` |
| Denying actions without a record | Repudiation | Every plan and rollout writes an audit row with the policy version, actor hash, request ID and outcome. | `services.py` audit writes; reconciliation list tests |
| Reading another tenant's plan | Information disclosure | Tenant-scoped query; another tenant's ID returns 404, not 403. | `test_other_tenant_cannot_read_a_plan`, `test_cross_tenant_rollout...` |
| Literal secret in a plan | Information disclosure | Policy refuses `INLINE_SECRET_VALUE`; the value is not echoed or stored. | `test_inline_secret_is_denied_and_the_value_is_not_echoed` |
| Secrets in git | Information disclosure | `secret.yaml` declares no values; the manifest test fails if one is added. | `test_no_inline_secret_values_anywhere_in_the_manifests`, `test_checker_catches_an_inline_secret...` |
| Prompt injection in the purpose field | Tampering (decision) | Decisions come from code, not from text; the purpose is stored as data. | `test_prompt_injection_in_purpose_cannot_override_policy` |
| SQL metacharacters | Tampering | SQLAlchemy parameters only. | `test_sql_metacharacters_in_purpose_are_stored_as_data` |
| Source-file read (path traversal) | Information disclosure | The source reader is an allowlist of names; no path input is accepted. | `test_source_traversal_attempts_are_refused` |
| Stack traces to clients | Information disclosure | Generic 500 message; validation errors show a field only. | `test_error_bodies_never_leak_stack_details`, `main.py` handler |
| Floods of plans or rollouts | Denial of service | Deadlines, bounded reads, single write, connection pool limits. **No per-client rate limit yet.** | Residual risk R3 |
| A hung cluster write | Denial of service | Deadline cancels the write; if it landed, the outcome is `unknown` and not retried. | `test_lost_acknowledgement_is_unknown_and_never_retried` |
| Pod escape or privilege | Elevation | Non-root, read-only root FS, all capabilities dropped, no SA token, default-deny NetworkPolicy. | `test_containers_run_non_root_with_read_only_root_fs`, `test_network_policy_is_default_deny...` |
| Caller reaches the API directly | Elevation | Only the UI is on the Ingress; the API Service is ClusterIP. | `test_ingress_exposes_only_the_ui_service` |

## Residual risks

- **R1. The UI holds an operator key.** The nginx proxy (and the Vite dev proxy) adds the key to every `/api` request. Any
  visitor of the UI acts with the operator's rights. Accept only for a local or single-user deployment. Production needs
  per-user OIDC and a backend-for-frontend that maps the user to a key.
- **R2. The fixture cluster is not a real cluster.** A rollout's `applied` result describes the fixture, not Kubernetes.
- **R3. No per-client rate limiting.** Deadlines and bounded retries limit the cost of one request, not the rate of many.
- **R4. Keys in plain environment variables.** `AUTH_KEYS` is an environment value. In Kubernetes it comes from a Secret;
  rotation and audit of key use are deferred.
- **R5. Traces stay in memory and show span names and attributes**, not payloads. A restart loses them.
- **R6. Image digests in the manifests are placeholders.** The policy checks the shape of a digest, not that the image exists or is signed.
