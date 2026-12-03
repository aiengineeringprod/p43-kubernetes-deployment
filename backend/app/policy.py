"""Deterministic deployment policy. The model never decides these; every plan passes through here."""

from __future__ import annotations

import re

from app.contracts import DeploymentSpec, Violation

DIGEST_RE = re.compile(r"^[a-z0-9.\-/]+(:[A-Za-z0-9._-]+)?@sha256:[a-f0-9]{64}$")
SECRET_NAME_RE = re.compile(r"(PASSWORD|SECRET|TOKEN|API_KEY|PRIVATE_KEY|CREDENTIAL)", re.IGNORECASE)
FORBIDDEN_NAMESPACES = frozenset({"default", "kube-system", "kube-public", "kube-node-lease"})
MIN_PRODUCTION_REPLICAS = 2


def evaluate(spec: DeploymentSpec, max_policy_replicas: int = 10) -> list[Violation]:
    """Return every policy violation. An empty list means the plan is allowed."""
    found: list[Violation] = []

    def add(code: str, field: str, message: str) -> None:
        found.append(Violation(code=code, field=field, message=message))

    if spec.namespace in FORBIDDEN_NAMESPACES:
        add("NAMESPACE_DENIED", "namespace", f"Namespace {spec.namespace} is reserved for the cluster.")
    if not DIGEST_RE.match(spec.image):
        add("IMAGE_NOT_PINNED", "image", "Image must be pinned by a sha256 digest; tags such as latest are refused.")

    res = spec.resources
    if res.cpu_limit_m < res.cpu_request_m:
        add("LIMIT_BELOW_REQUEST", "resources.cpu_limit_m", "CPU limit is below the CPU request.")
    if res.memory_limit_mi < res.memory_request_mi:
        add("LIMIT_BELOW_REQUEST", "resources.memory_limit_mi", "Memory limit is below the memory request.")

    probes = spec.probes
    if not probes.readiness_path:
        add("PROBE_MISSING", "probes.readiness_path", "A readiness probe is required so traffic waits for ready pods.")
    if not probes.liveness_path:
        add("PROBE_MISSING", "probes.liveness_path", "A liveness probe is required so hung pods restart.")
    for field, path in (("probes.readiness_path", probes.readiness_path), ("probes.liveness_path", probes.liveness_path)):
        if path and not path.startswith("/"):
            add("PROBE_PATH_INVALID", field, "Probe paths must be absolute, starting with a slash.")

    sc = spec.scaling
    if sc.min_replicas > sc.max_replicas or sc.max_replicas > max_policy_replicas:
        add("REPLICA_BOUNDS", "scaling", f"min_replicas must not exceed max_replicas, and max_replicas is capped at {max_policy_replicas}.")
    if not sc.min_replicas <= spec.replicas <= sc.max_replicas:
        add("REPLICA_OUT_OF_BOUNDS", "replicas", "replicas must sit between scaling.min_replicas and scaling.max_replicas.")
    if spec.namespace.startswith("prod") and sc.min_replicas < MIN_PRODUCTION_REPLICAS:
        add("SINGLE_REPLICA_IN_PROD", "scaling.min_replicas", "Production workloads need at least two replicas.")
    if sc.pdb_min_available >= sc.min_replicas:
        add("PDB_BLOCKS_ALL_EVICTIONS", "scaling.pdb_min_available", "pdb_min_available must stay below min_replicas or no pod can be drained.")

    if not spec.network_policy_default_deny:
        add("NETWORK_POLICY_NOT_DEFAULT_DENY", "network_policy_default_deny", "Ingress and egress must start from a default-deny policy.")
    if not spec.run_as_non_root:
        add("ROOT_CONTAINER", "run_as_non_root", "Containers must run as a non-root user.")
    if not spec.read_only_root_fs:
        add("WRITABLE_ROOT_FS", "read_only_root_fs", "The root filesystem must be read-only; use an emptyDir for scratch space.")

    seen: set[str] = set()
    for index, env in enumerate(spec.env):
        if env.name in seen:
            add("DUPLICATE_ENV", f"env[{index}].name", f"Environment variable {env.name} is declared twice.")
        seen.add(env.name)
        if env.value is not None and SECRET_NAME_RE.search(env.name):
            add("INLINE_SECRET_VALUE", f"env[{index}].value", "A secret-like variable carries a literal value. Use secret_ref instead.")
    return found


def decide(violations: list[Violation]) -> str:
    return "deny" if violations else "allow"
