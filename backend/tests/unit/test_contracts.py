import pytest
from pydantic import ValidationError

from app.contracts import DeploymentSpec, EnvVar, PlanRequest
from tests.support import VALID_SPEC, plan_body, spec


def test_valid_spec_is_accepted():
    assert DeploymentSpec.model_validate(VALID_SPEC).service == "agent-api"


def test_unknown_field_is_rejected():
    with pytest.raises(ValidationError):
        DeploymentSpec.model_validate(spec(tenant_id="tenant-b"))


def test_tenant_in_request_body_is_rejected():
    body = plan_body()
    body["tenant_id"] = "tenant-b"
    with pytest.raises(ValidationError):
        PlanRequest.model_validate(body)


@pytest.mark.parametrize("deadline,ok", [(99, False), (100, True), (30000, True), (30001, False)])
def test_deadline_boundaries(deadline, ok):
    if ok:
        assert DeploymentSpec.model_validate(spec(deadline_ms=deadline)).deadline_ms == deadline
    else:
        with pytest.raises(ValidationError):
            DeploymentSpec.model_validate(spec(deadline_ms=deadline))


def test_env_needs_exactly_one_source():
    with pytest.raises(ValidationError):
        EnvVar(name="DB_PASSWORD")
    with pytest.raises(ValidationError):
        EnvVar(name="DB_PASSWORD", value="x", secret_ref="db/password")


def test_secret_ref_must_name_secret_and_key():
    assert EnvVar(name="DB_PASSWORD", secret_ref="agent-db/password").secret_ref == "agent-db/password"
    with pytest.raises(ValidationError):
        EnvVar(name="DB_PASSWORD", secret_ref="no-slash-here")


def test_schema_version_must_be_v1():
    with pytest.raises(ValidationError):
        DeploymentSpec.model_validate(spec(schema_version="v2"))


def test_service_name_pattern_rejects_uppercase():
    with pytest.raises(ValidationError):
        DeploymentSpec.model_validate(spec(service="Agent_API"))
