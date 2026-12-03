"""Runtime configuration. Secrets come from the environment; nothing secret is committed."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

API_VERSION = "v1"
POLICY_VERSION = "2026-12-03.1"
SERVICE_NAME = "p43-agent-platform"
SERVICE_VERSION = "1.0.0"

BACKEND_DIR = Path(__file__).resolve().parents[1]
DEFAULT_MANIFEST_DIR = BACKEND_DIR.parent / "deploy" / "kubernetes"

SCOPES = ("deployments.read", "deployments.write", "deployments.apply", "ops.read")
MIN_KEY_LENGTH = 16


@dataclass(frozen=True)
class Principal:
    """The identity a valid X-API-Key maps to. Tenant comes from here, never from the request body."""

    tenant_id: str
    caller: str
    scopes: frozenset[str]


def parse_auth_keys(raw: str) -> dict[str, Principal]:
    """Parse the AUTH_KEYS JSON: {"<key>": {"tenant_id", "caller", "scopes": [...]}}."""
    data = json.loads(raw or "{}")
    if not isinstance(data, dict):
        raise ValueError("AUTH_KEYS must be a JSON object")
    keys: dict[str, Principal] = {}
    for key, entry in data.items():
        if len(key) < MIN_KEY_LENGTH:
            raise ValueError(f"AUTH_KEYS keys must be at least {MIN_KEY_LENGTH} characters")
        scopes = frozenset(entry.get("scopes", []))
        unknown = scopes - set(SCOPES)
        if unknown:
            raise ValueError(f"unknown scopes in AUTH_KEYS: {sorted(unknown)}")
        keys[key] = Principal(tenant_id=entry["tenant_id"], caller=entry["caller"], scopes=scopes)
    return keys


@dataclass(frozen=True)
class Settings:
    database_url: str
    auth_keys: dict[str, Principal] = field(default_factory=dict)
    manifest_dir: Path = DEFAULT_MANIFEST_DIR
    # Only the in-memory fixture cluster is implemented. A live Kubernetes adapter is deferred.
    cluster_adapter: str = "fixture"
    # Bounded reads: retries apply to reads only. Writes are never retried.
    read_retries: int = 2
    max_policy_replicas: int = 10

    @classmethod
    def from_env(cls) -> Settings:
        return cls(
            database_url=os.environ["DATABASE_URL"],
            auth_keys=parse_auth_keys(os.getenv("AUTH_KEYS", "{}")),
            manifest_dir=Path(os.getenv("MANIFEST_DIR", str(DEFAULT_MANIFEST_DIR))),
            cluster_adapter=os.getenv("CLUSTER_ADAPTER", "fixture"),
            read_retries=int(os.getenv("READ_RETRIES", "2")),
            max_policy_replicas=int(os.getenv("MAX_POLICY_REPLICAS", "10")),
        )
