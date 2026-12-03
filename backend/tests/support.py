"""Shared fixtures data: fixture API keys (local only), a valid deployment spec, and test settings."""

from __future__ import annotations

import copy
import os
from typing import Any

from app.config import Principal, Settings

KEY_A_OPERATOR = "operator-key-tenant-a-0001"
KEY_A_READER = "reader-key-tenant-a-0002"
KEY_B_OPERATOR = "operator-key-tenant-b-0003"

AUTH = {
    KEY_A_OPERATOR: Principal("tenant-a", "ui-operator", frozenset({"deployments.read", "deployments.write", "deployments.apply", "ops.read"})),
    KEY_A_READER: Principal("tenant-a", "reader", frozenset({"deployments.read"})),
    KEY_B_OPERATOR: Principal("tenant-b", "operator-b", frozenset({"deployments.read", "deployments.write", "deployments.apply"})),
}

OP_A = {"X-API-Key": KEY_A_OPERATOR}
READER_A = {"X-API-Key": KEY_A_READER}
OP_B = {"X-API-Key": KEY_B_OPERATOR}

DIGEST = "sha256:" + "a" * 64

VALID_SPEC: dict[str, Any] = {
    "schema_version": "v1",
    "service": "agent-api",
    "namespace": "p43-staging",
    "image": "registry.example.test/p43/agent-api@" + DIGEST,
    "replicas": 2,
    "resources": {"cpu_request_m": 250, "cpu_limit_m": 500, "memory_request_mi": 256, "memory_limit_mi": 512},
    "probes": {"readiness_path": "/health/ready", "liveness_path": "/health/live", "period_seconds": 10},
    "scaling": {"min_replicas": 2, "max_replicas": 6, "cpu_target_percent": 70, "pdb_min_available": 1},
    "env": [{"name": "DB_PASSWORD", "secret_ref": "agent-db/password"}, {"name": "LOG_LEVEL", "value": "info"}],
    "network_policy_default_deny": True,
    "run_as_non_root": True,
    "read_only_root_fs": True,
    "deadline_ms": 2000,
}


def spec(**overrides: Any) -> dict[str, Any]:
    """A valid spec with top-level overrides applied to a deep copy."""
    data = copy.deepcopy(VALID_SPEC)
    data.update(overrides)
    return data


def plan_body(purpose: str = "Roll out the agent API to staging", **spec_overrides: Any) -> dict[str, Any]:
    return {"spec": spec(**spec_overrides), "purpose": purpose, "correlation_id": "change-2026-1203-001"}


def database_url() -> str | None:
    return os.getenv("TEST_DATABASE_URL")


def make_settings(url: str, **overrides: Any) -> Settings:
    return Settings(database_url=url, auth_keys=AUTH, **overrides)
