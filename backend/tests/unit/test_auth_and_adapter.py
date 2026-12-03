import asyncio

import pytest

from app.cluster import FixtureCluster, WriteProgress, build_cluster
from app.config import Settings, parse_auth_keys
from app.contracts import DeploymentSpec
from app.services import DeploymentService
from tests.support import spec


def test_auth_keys_must_be_long_enough():
    with pytest.raises(ValueError):
        parse_auth_keys('{"short": {"tenant_id": "t", "caller": "c", "scopes": []}}')


def test_unknown_scope_is_refused():
    with pytest.raises(ValueError):
        parse_auth_keys('{"a-long-enough-key-123": {"tenant_id": "t", "caller": "c", "scopes": ["root"]}}')


def test_valid_auth_keys_parse_to_principals():
    keys = parse_auth_keys('{"a-long-enough-key-123": {"tenant_id": "t1", "caller": "c1", "scopes": ["ops.read"]}}')
    principal = keys["a-long-enough-key-123"]
    assert principal.tenant_id == "t1" and principal.scopes == frozenset({"ops.read"})


def test_only_the_fixture_adapter_is_implemented():
    assert isinstance(build_cluster("fixture"), FixtureCluster)
    with pytest.raises(RuntimeError):
        build_cluster("kubernetes")


def _service(retries: int = 2) -> tuple[DeploymentService, FixtureCluster]:
    cluster = FixtureCluster()
    settings = Settings(database_url="postgresql+asyncpg://unused", read_retries=retries)
    return DeploymentService(None, cluster, settings), cluster


def _spec(deadline_ms: int = 200) -> DeploymentSpec:
    return DeploymentSpec.model_validate(spec(deadline_ms=deadline_ms))


async def test_clean_apply_succeeds_in_one_read():
    service, cluster = _service()
    result = await service._apply("t/ns/svc", _spec(), "applied")
    assert (result.outcome, result.read_attempts, result.wrote) == ("applied", 1, True)
    assert cluster.objects["t/ns/svc"] == 1


async def test_transient_reads_are_retried_within_the_bound():
    service, _ = _service(retries=2)
    result = await service._apply("t/ns/svc", _spec(), "transient_read_error")
    assert result.outcome == "applied" and result.read_attempts == 3


async def test_transient_reads_fail_when_retries_are_exhausted():
    service, cluster = _service(retries=1)
    result = await service._apply("t/ns/svc", _spec(), "transient_read_error")
    assert (result.outcome, result.error_code, result.wrote) == ("failed", "DEPENDENCY_UNAVAILABLE", False)
    assert cluster.objects == {}


async def test_deadline_before_write_fails_without_changing_state():
    service, cluster = _service()
    result = await service._apply("t/ns/svc", _spec(), "timeout_before_apply")
    assert (result.outcome, result.error_code, result.wrote) == ("failed", "DEPENDENCY_TIMEOUT", False)
    assert cluster.objects == {}


async def test_lost_acknowledgement_is_unknown_and_never_retried():
    service, cluster = _service()
    result = await service._apply("t/ns/svc", _spec(), "timeout_after_apply")
    assert (result.outcome, result.error_code, result.wrote) == ("unknown", "UNKNOWN_REMOTE_OUTCOME", True)
    assert result.read_attempts == 1
    assert cluster.objects["t/ns/svc"] == 1  # the write landed exactly once


async def test_write_progress_flag_is_set_before_a_hang():
    cluster = FixtureCluster()
    progress = WriteProgress()
    with pytest.raises(asyncio.TimeoutError):
        await asyncio.wait_for(cluster.write("k", 1, "timeout_after_apply", progress), timeout=0.05)
    assert progress.wrote is True
