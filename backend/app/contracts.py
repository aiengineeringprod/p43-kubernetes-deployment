"""Versioned request and response contracts (schema_version v1). Unknown fields are rejected."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

SERVICE_PATTERN = r"^[a-z][a-z0-9-]{2,40}$"
NAMESPACE_PATTERN = r"^[a-z][a-z0-9-]{1,39}$"
SECRET_REF_PATTERN = r"^[a-z0-9][a-z0-9-]{0,61}/[A-Za-z0-9._-]{1,63}$"
ENV_NAME_PATTERN = r"^[A-Z][A-Z0-9_]{0,63}$"
CORRELATION_PATTERN = r"^[A-Za-z0-9._:-]+$"

Scenario = Literal["applied", "timeout_before_apply", "timeout_after_apply", "transient_read_error"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Resources(Strict):
    cpu_request_m: int = Field(ge=10, le=8000, description="CPU request in millicores.")
    cpu_limit_m: int = Field(ge=10, le=16000, description="CPU limit in millicores.")
    memory_request_mi: int = Field(ge=16, le=16384, description="Memory request in MiB.")
    memory_limit_mi: int = Field(ge=16, le=32768, description="Memory limit in MiB.")


class Probes(Strict):
    readiness_path: str | None = Field(default=None, max_length=128)
    liveness_path: str | None = Field(default=None, max_length=128)
    period_seconds: int = Field(default=10, ge=1, le=300)


class Scaling(Strict):
    min_replicas: int = Field(ge=1, le=50)
    max_replicas: int = Field(ge=1, le=50)
    cpu_target_percent: int = Field(ge=1, le=100)
    pdb_min_available: int = Field(ge=0, le=50)


class EnvVar(Strict):
    name: str = Field(pattern=ENV_NAME_PATTERN)
    value: str | None = Field(default=None, max_length=256)
    secret_ref: str | None = Field(default=None, pattern=SECRET_REF_PATTERN, description="Secret name and key, e.g. db/password.")

    @model_validator(mode="after")
    def exactly_one_source(self) -> EnvVar:
        if (self.value is None) == (self.secret_ref is None):
            raise ValueError("set exactly one of value or secret_ref")
        return self


class DeploymentSpec(Strict):
    schema_version: Literal["v1"]
    service: str = Field(pattern=SERVICE_PATTERN, description="Workload name.")
    namespace: str = Field(pattern=NAMESPACE_PATTERN)
    image: str = Field(min_length=3, max_length=256, description="Image reference, pinned by sha256 digest.")
    replicas: int = Field(ge=1, le=50)
    resources: Resources
    probes: Probes = Field(default_factory=Probes)
    scaling: Scaling
    env: list[EnvVar] = Field(default_factory=list, max_length=50)
    network_policy_default_deny: bool = True
    run_as_non_root: bool = True
    read_only_root_fs: bool = True
    deadline_ms: int = Field(default=2000, ge=100, le=30000)


class PlanRequest(Strict):
    spec: DeploymentSpec
    purpose: str = Field(min_length=3, max_length=200, description="Why the plan is requested.")
    correlation_id: str = Field(min_length=1, max_length=64, pattern=CORRELATION_PATTERN)

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [
                {
                    "spec": {
                        "schema_version": "v1",
                        "service": "agent-api",
                        "namespace": "p43-agent",
                        "image": "registry.example.test/agent-api@sha256:" + "a" * 64,
                        "replicas": 2,
                        "resources": {"cpu_request_m": 250, "cpu_limit_m": 500, "memory_request_mi": 256, "memory_limit_mi": 512},
                        "probes": {"readiness_path": "/health/ready", "liveness_path": "/health/live", "period_seconds": 10},
                        "scaling": {"min_replicas": 2, "max_replicas": 6, "cpu_target_percent": 70, "pdb_min_available": 1},
                        "env": [{"name": "DB_PASSWORD", "secret_ref": "agent-db/password"}, {"name": "LOG_LEVEL", "value": "info"}],
                        "deadline_ms": 2000,
                    },
                    "purpose": "Roll out the agent API to the staging namespace",
                    "correlation_id": "change-2026-1203-001",
                }
            ]
        },
    )


class Violation(BaseModel):
    code: str
    field: str
    message: str


class PlanView(BaseModel):
    plan_id: str
    schema_version: Literal["v1"] = "v1"
    policy_version: str
    decision: Literal["allow", "deny"]
    service: str
    namespace: str
    replicas: int
    caller: str
    purpose: str
    correlation_id: str
    violations: list[Violation]
    request_id: str
    created_at: datetime


class PlanList(BaseModel):
    items: list[PlanView]


class RolloutRequest(Strict):
    fixture_scenario: Scenario = Field(
        default="applied",
        description="Fixture-only failure script for the in-memory cluster. Ignored by a live adapter.",
    )

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={"examples": [{"fixture_scenario": "timeout_after_apply"}, {"fixture_scenario": "applied"}]},
    )


class RolloutView(BaseModel):
    rollout_id: str
    plan_id: str
    outcome: Literal["applied", "failed", "unknown"]
    error_code: str | None
    scenario: str
    read_attempts: int
    wrote: bool
    deadline_ms: int
    detail: str
    request_id: str
    created_at: datetime


class RolloutList(BaseModel):
    items: list[RolloutView]


class ErrorBody(BaseModel):
    code: str
    message: str


class ErrorEnvelope(BaseModel):
    error: ErrorBody
    request_id: str


class ScalingSimRequest(Strict):
    min_replicas: int = Field(ge=1, le=50)
    max_replicas: int = Field(ge=1, le=50)
    start_replicas: int = Field(ge=1, le=50)
    cpu_target_percent: int = Field(ge=1, le=100)
    stabilization_ticks: int = Field(default=3, ge=1, le=10, description="Scale-down uses the highest recommendation in this window.")
    metrics: list[float] = Field(min_length=1, max_length=200, description="Observed CPU utilisation percent per tick, 0 to 1000.")

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [
                {"min_replicas": 2, "max_replicas": 6, "start_replicas": 2, "cpu_target_percent": 70, "stabilization_ticks": 3, "metrics": [40, 95, 130, 160, 120, 60, 30, 25, 20]}
            ]
        },
    )


class ScalingTick(BaseModel):
    tick: int
    metric_percent: float
    current: int
    recommended: int
    applied: int
    action: Literal["scale_up", "scale_down", "hold"]


class ScalingSimResponse(BaseModel):
    policy_version: str
    ticks: list[ScalingTick]
    final_replicas: int


class TopologyNode(BaseModel):
    id: str
    kind: str
    name: str
    detail: dict[str, Any]


class TopologyEdge(BaseModel):
    source: str
    target: str
    relation: str


class TopologyView(BaseModel):
    source: Literal["manifests"] = "manifests"
    live_cluster: Literal[False] = False
    note: str
    nodes: list[TopologyNode]
    edges: list[TopologyEdge]


class ManifestFinding(BaseModel):
    code: str
    file: str
    message: str


class ManifestCheck(BaseModel):
    files: list[str]
    kinds: list[str]
    findings: list[ManifestFinding]
    passed: bool


class SourceView(BaseModel):
    module: str
    path: str
    language: str
    lines: int
    content: str


class SpanView(BaseModel):
    name: str
    trace_id: str
    span_id: str
    duration_ms: float
    attributes: dict[str, str | int | float | bool]


class SpanList(BaseModel):
    items: list[SpanView]
