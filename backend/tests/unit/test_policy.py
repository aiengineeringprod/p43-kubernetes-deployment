import pytest

from app.contracts import DeploymentSpec
from app.policy import decide, evaluate
from tests.support import DIGEST, VALID_SPEC, spec


def load(**overrides):
    return DeploymentSpec.model_validate(spec(**overrides))


def codes(**overrides):
    return sorted({v.code for v in evaluate(load(**overrides))})


def test_valid_plan_is_allowed():
    violations = evaluate(load())
    assert violations == []
    assert decide(violations) == "allow"


def test_tag_image_is_refused_and_digest_is_required():
    assert "IMAGE_NOT_PINNED" in codes(image="registry.example.test/p43/agent-api:latest")
    assert "IMAGE_NOT_PINNED" not in codes(image="registry.example.test/p43/agent-api@" + DIGEST)


def test_limit_below_request_is_refused():
    resources = dict(VALID_SPEC["resources"], cpu_limit_m=100, cpu_request_m=200)
    assert "LIMIT_BELOW_REQUEST" in codes(resources=resources)


def test_missing_probes_are_refused():
    assert "PROBE_MISSING" in codes(probes={"readiness_path": None, "liveness_path": "/health/live"})


def test_probe_path_must_be_absolute():
    assert "PROBE_PATH_INVALID" in codes(probes={"readiness_path": "health", "liveness_path": "/health/live"})


def test_production_needs_two_replicas_boundary():
    assert "SINGLE_REPLICA_IN_PROD" in codes(namespace="prod-eu", replicas=1, scaling={"min_replicas": 1, "max_replicas": 4, "cpu_target_percent": 70, "pdb_min_available": 0})
    assert "SINGLE_REPLICA_IN_PROD" not in codes(namespace="prod-eu", replicas=2)


def test_replicas_at_max_is_allowed_and_one_above_is_refused():
    scaling = dict(VALID_SPEC["scaling"], max_replicas=6)
    assert "REPLICA_OUT_OF_BOUNDS" not in codes(replicas=6, scaling=scaling)
    assert "REPLICA_OUT_OF_BOUNDS" in codes(replicas=7, scaling=scaling)


def test_pdb_must_leave_one_pod_drainable_boundary():
    assert "PDB_BLOCKS_ALL_EVICTIONS" not in codes(scaling=dict(VALID_SPEC["scaling"], pdb_min_available=1))
    assert "PDB_BLOCKS_ALL_EVICTIONS" in codes(scaling=dict(VALID_SPEC["scaling"], pdb_min_available=2))


@pytest.mark.parametrize("namespace", ["default", "kube-system"])
def test_reserved_namespaces_are_denied(namespace):
    assert "NAMESPACE_DENIED" in codes(namespace=namespace)


def test_inline_secret_value_is_refused_but_secret_ref_is_fine():
    inline = [{"name": "DB_PASSWORD", "value": "hunter2"}]
    assert "INLINE_SECRET_VALUE" in codes(env=inline)
    assert "INLINE_SECRET_VALUE" not in codes(env=[{"name": "DB_PASSWORD", "secret_ref": "agent-db/password"}])


def test_non_root_and_read_only_root_are_required():
    assert "ROOT_CONTAINER" in codes(run_as_non_root=False)
    assert "WRITABLE_ROOT_FS" in codes(read_only_root_fs=False)
    assert "NETWORK_POLICY_NOT_DEFAULT_DENY" in codes(network_policy_default_deny=False)


def test_duplicate_env_is_refused():
    env = [{"name": "LOG_LEVEL", "value": "info"}, {"name": "LOG_LEVEL", "value": "debug"}]
    assert "DUPLICATE_ENV" in codes(env=env)
