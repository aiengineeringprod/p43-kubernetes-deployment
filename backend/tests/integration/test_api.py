"""API contract tests against a real PostgreSQL test database."""

import uuid

import pytest

from tests.support import OP_A, OP_B, READER_A, plan_body

pytestmark = pytest.mark.db


async def make_plan(client, headers=OP_A, key=None, **spec_overrides):
    extra = {"Idempotency-Key": key} if key else {}
    response = await client.post("/api/v1/deployments/plans", json=plan_body(**spec_overrides), headers={**headers, **extra})
    return response


async def test_liveness_and_readiness_probes_answer_without_a_key(client):
    assert (await client.get("/health/live")).status_code == 200
    ready = await client.get("/health/ready")
    assert ready.status_code == 200 and ready.json()["status"] == "ready"


async def test_valid_plan_is_allowed_and_recorded(client):
    response = await make_plan(client)
    assert response.status_code == 201
    body = response.json()
    assert body["decision"] == "allow" and body["violations"] == []
    assert body["policy_version"] and body["request_id"]


async def test_unpinned_image_is_denied_with_a_violation(client):
    body = (await make_plan(client, image="registry.example.test/p43/agent-api:latest")).json()
    assert body["decision"] == "deny"
    assert [v["code"] for v in body["violations"]] == ["IMAGE_NOT_PINNED"]


@pytest.mark.parametrize("replicas,expected", [(6, 201), (7, 201)])
async def test_replica_boundary_is_reported_as_policy_not_crash(client, replicas, expected):
    response = await make_plan(client, replicas=replicas)
    assert response.status_code == expected
    if replicas == 7:
        assert response.json()["decision"] == "deny"


async def test_missing_key_is_401_with_error_envelope(client):
    response = await client.post("/api/v1/deployments/plans", json=plan_body())
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHENTICATED"
    assert response.json()["request_id"]


async def test_unknown_key_is_401(client):
    response = await client.post("/api/v1/deployments/plans", json=plan_body(), headers={"X-API-Key": "not-a-real-key-000000"})
    assert response.status_code == 401


async def test_reader_key_cannot_plan_and_gets_403(client):
    response = await make_plan(client, headers=READER_A)
    assert response.status_code == 403 and response.json()["error"]["code"] == "FORBIDDEN"


async def test_tenant_in_body_is_refused_with_validation_error(client):
    body = plan_body()
    body["tenant_id"] = "tenant-b"
    response = await client.post("/api/v1/deployments/plans", json=body, headers=OP_A)
    assert response.status_code == 422 and response.json()["error"]["code"] == "VALIDATION_FAILED"


async def test_idempotent_replay_returns_the_same_plan(client):
    key = f"plan-{uuid.uuid4()}"
    first = (await make_plan(client, key=key)).json()
    second = (await make_plan(client, key=key)).json()
    assert first["plan_id"] == second["plan_id"]


async def test_same_key_with_a_different_body_is_a_conflict(client):
    key = f"plan-{uuid.uuid4()}"
    await make_plan(client, key=key)
    response = await make_plan(client, key=key, replicas=3)
    assert response.status_code == 409 and response.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"


async def test_plan_is_readable_and_listed_for_its_own_tenant(client):
    plan_id = (await make_plan(client)).json()["plan_id"]
    assert (await client.get(f"/api/v1/deployments/plans/{plan_id}", headers=READER_A)).status_code == 200
    listed = (await client.get("/api/v1/deployments/plans", headers=OP_A)).json()["items"]
    assert [item["plan_id"] for item in listed] == [plan_id]


async def test_other_tenant_cannot_read_a_plan(client):
    plan_id = (await make_plan(client)).json()["plan_id"]
    response = await client.get(f"/api/v1/deployments/plans/{plan_id}", headers=OP_B)
    assert response.status_code == 404 and response.json()["error"]["code"] == "NOT_FOUND"


async def test_rollout_requires_an_idempotency_key(client):
    plan_id = (await make_plan(client)).json()["plan_id"]
    response = await client.post(f"/api/v1/deployments/plans/{plan_id}/rollouts", json={}, headers=OP_A)
    assert response.status_code == 400


async def test_denied_plan_cannot_roll_out(client):
    plan_id = (await make_plan(client, image="registry.example.test/p43/agent-api:latest")).json()["plan_id"]
    response = await client.post(f"/api/v1/deployments/plans/{plan_id}/rollouts", json={}, headers={**OP_A, "Idempotency-Key": "r-1"})
    assert response.status_code == 409 and response.json()["error"]["code"] == "PLAN_DENIED"


async def rollout(client, plan_id, scenario, key=None, deadline=None, **spec):
    key = key or f"rollout-{uuid.uuid4()}"
    response = await client.post(
        f"/api/v1/deployments/plans/{plan_id}/rollouts",
        json={"fixture_scenario": scenario},
        headers={**OP_A, "Idempotency-Key": key},
    )
    return response


async def plan_with_deadline(client, deadline_ms=200):
    return (await make_plan(client, deadline_ms=deadline_ms)).json()["plan_id"]


async def test_clean_rollout_is_applied(client):
    plan_id = await plan_with_deadline(client)
    body = (await rollout(client, plan_id, "applied")).json()
    assert body["outcome"] == "applied" and body["error_code"] is None and body["wrote"] is True


async def test_transient_read_errors_are_absorbed_by_bounded_retries(client):
    plan_id = await plan_with_deadline(client)
    body = (await rollout(client, plan_id, "transient_read_error")).json()
    assert body["outcome"] == "applied" and body["read_attempts"] == 3


async def test_deadline_before_write_fails_and_writes_nothing(client):
    plan_id = await plan_with_deadline(client)
    body = (await rollout(client, plan_id, "timeout_before_apply")).json()
    assert body["outcome"] == "failed" and body["error_code"] == "DEPENDENCY_TIMEOUT" and body["wrote"] is False


async def test_lost_acknowledgement_is_unknown_and_not_retried(client):
    plan_id = await plan_with_deadline(client)
    body = (await rollout(client, plan_id, "timeout_after_apply")).json()
    assert body["outcome"] == "unknown" and body["error_code"] == "UNKNOWN_REMOTE_OUTCOME"
    assert body["wrote"] is True and body["read_attempts"] == 1


async def test_rollout_replay_with_the_same_key_returns_the_stored_attempt(client):
    plan_id = await plan_with_deadline(client)
    key = f"rollout-{uuid.uuid4()}"
    first = (await rollout(client, plan_id, "applied", key=key)).json()
    second = (await rollout(client, plan_id, "applied", key=key)).json()
    assert first["rollout_id"] == second["rollout_id"]


async def test_reconciliation_lists_attempts_for_the_plan(client):
    plan_id = await plan_with_deadline(client)
    await rollout(client, plan_id, "timeout_after_apply")
    items = (await client.get(f"/api/v1/deployments/plans/{plan_id}/rollouts", headers=OP_A)).json()["items"]
    assert items[0]["outcome"] == "unknown"


async def test_other_tenant_cannot_roll_out_a_plan(client):
    plan_id = await plan_with_deadline(client)
    response = await client.post(
        f"/api/v1/deployments/plans/{plan_id}/rollouts",
        json={"fixture_scenario": "applied"},
        headers={**OP_B, "Idempotency-Key": "steal-1"},
    )
    assert response.status_code == 404


async def test_scaling_simulation_returns_ticks_and_rejects_bad_start(client):
    ok = await client.post(
        "/api/v1/scaling/simulations",
        json={"min_replicas": 2, "max_replicas": 6, "start_replicas": 2, "cpu_target_percent": 70, "metrics": [40, 95, 130]},
        headers=READER_A,
    )
    assert ok.status_code == 200 and len(ok.json()["ticks"]) == 3
    bad = await client.post(
        "/api/v1/scaling/simulations",
        json={"min_replicas": 2, "max_replicas": 6, "start_replicas": 9, "cpu_target_percent": 70, "metrics": [40]},
        headers=READER_A,
    )
    assert bad.status_code == 422


async def test_topology_and_manifest_check_are_served(client):
    topology = (await client.get("/api/v1/topology", headers=READER_A)).json()
    assert topology["live_cluster"] is False and topology["nodes"]
    check = (await client.get("/api/v1/manifests/check", headers=READER_A)).json()
    assert check["passed"] is True


async def test_source_allowlist_serves_listed_modules_only(client):
    ok = await client.get("/api/v1/source/policy", headers=READER_A)
    assert ok.status_code == 200 and "def evaluate" in ok.json()["content"]
    assert (await client.get("/api/v1/source/secrets", headers=READER_A)).status_code == 404


async def test_traces_and_metrics_are_queryable_for_ops(client):
    await make_plan(client)
    spans = (await client.get("/api/v1/observability/traces", headers=OP_A)).json()["items"]
    assert any(item["name"] == "policy.evaluate" for item in spans)
    metrics = await client.get("/metrics", headers=OP_A)
    assert metrics.status_code == 200 and "p43_plans_total" in metrics.text
    assert (await client.get("/metrics", headers=READER_A)).status_code == 403


async def test_openapi_has_summaries_tags_and_examples(client):
    spec = (await client.get("/openapi.json")).json()
    operation = spec["paths"]["/api/v1/deployments/plans"]["post"]
    assert operation["summary"] and operation["tags"]
    assert "examples" in spec["components"]["schemas"]["PlanRequest"]
    assert "/docs" in (await client.get("/docs")).text or (await client.get("/docs")).status_code == 200


async def test_unknown_route_uses_the_error_envelope(client):
    response = await client.get("/api/v1/nope")
    assert response.status_code == 404 and response.json()["error"]["code"] == "NOT_FOUND"
    assert response.json()["request_id"]


async def test_plan_and_rollout_write_hashed_audit_rows(client, app):
    from sqlalchemy import select

    from app.db import AuditRow

    plan_id = (await make_plan(client)).json()["plan_id"]
    await client.post(
        f"/api/v1/deployments/plans/{plan_id}/rollouts",
        json={"fixture_scenario": "applied"},
        headers={**OP_A, "Idempotency-Key": f"audit-{uuid.uuid4()}"},
    )
    async with app.state.sessions() as session:
        rows = (await session.scalars(select(AuditRow).where(AuditRow.tenant_id == "tenant-a"))).all()
    assert sorted(row.action for row in rows) == ["deployment.plan", "deployment.rollout"]
    assert all(len(row.actor_hash) == 16 and row.policy_version and row.request_id for row in rows)
    assert all("ui-operator" not in row.actor_hash for row in rows)
