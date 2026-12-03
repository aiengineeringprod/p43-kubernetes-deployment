"""Offline checks for the Kubernetes manifests in deploy/kubernetes.

This is a Python schema and policy check: required fields per kind, one kind per file, probes, resource
limits, non-root and read-only settings, no inline secret values, and a default-deny NetworkPolicy.
It does not replace kubeconform or a live API server; see docs/verification.md for what was run.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from app.contracts import ManifestCheck, ManifestFinding

SECRET_NAME_RE = re.compile(r"(PASSWORD|SECRET|TOKEN|API_KEY|PRIVATE_KEY|CREDENTIAL)", re.IGNORECASE)

API_VERSIONS: dict[str, str] = {
    "Namespace": "v1",
    "ConfigMap": "v1",
    "ServiceAccount": "v1",
    "Secret": "v1",
    "Service": "v1",
    "Deployment": "apps/v1",
    "Ingress": "networking.k8s.io/v1",
    "NetworkPolicy": "networking.k8s.io/v1",
    "HorizontalPodAutoscaler": "autoscaling/v2",
    "PodDisruptionBudget": "policy/v1",
}

REQUIRED_PATHS: dict[str, list[str]] = {
    "Namespace": [],
    "ConfigMap": [],
    "ServiceAccount": [],
    "Secret": [],
    "Service": ["spec.selector", "spec.ports"],
    "Deployment": ["spec.selector.matchLabels", "spec.template.spec.containers"],
    "Ingress": ["spec.rules"],
    "NetworkPolicy": ["spec.podSelector", "spec.policyTypes"],
    "HorizontalPodAutoscaler": ["spec.scaleTargetRef", "spec.minReplicas", "spec.maxReplicas", "spec.metrics"],
    "PodDisruptionBudget": ["spec.selector"],
}


@dataclass(frozen=True)
class ManifestFile:
    name: str
    documents: list[dict[str, Any]]


def get_path(document: dict[str, Any], dotted: str) -> Any:
    current: Any = document
    for part in dotted.split("."):
        if not isinstance(current, dict) or part not in current:
            return None
        current = current[part]
    return current


def load_manifests(directory: Path) -> list[ManifestFile]:
    files: list[ManifestFile] = []
    for path in sorted(directory.glob("*.yaml")):
        documents = [doc for doc in yaml.safe_load_all(path.read_text(encoding="utf-8")) if doc]
        files.append(ManifestFile(path.name, documents))
    return files


def _is_default_deny(document: dict[str, Any]) -> bool:
    return (
        document.get("kind") == "NetworkPolicy"
        and get_path(document, "spec.podSelector") == {}
        and set(get_path(document, "spec.policyTypes") or []) == {"Ingress", "Egress"}
        and not get_path(document, "spec.ingress")
        and not get_path(document, "spec.egress")
    )


def check_directory(directory: Path) -> ManifestCheck:
    findings: list[ManifestFinding] = []
    files = load_manifests(directory)
    kinds: set[str] = set()

    def add(code: str, file: str, message: str) -> None:
        findings.append(ManifestFinding(code=code, file=file, message=message))

    if not files:
        add("NO_MANIFESTS", str(directory), "No *.yaml manifests were found.")

    has_default_deny = False
    for manifest in files:
        file_kinds = {doc.get("kind") for doc in manifest.documents}
        if len(file_kinds) > 1:
            add("ONE_KIND_PER_FILE", manifest.name, f"File mixes kinds: {sorted(str(k) for k in file_kinds)}.")
        for document in manifest.documents:
            kind = str(document.get("kind"))
            kinds.add(kind)
            if kind not in API_VERSIONS:
                add("UNKNOWN_KIND", manifest.name, f"Kind {kind} is not in the supported set.")
                continue
            if document.get("apiVersion") != API_VERSIONS[kind]:
                add("API_VERSION", manifest.name, f"{kind} must use apiVersion {API_VERSIONS[kind]}.")
            if not get_path(document, "metadata.name"):
                add("NAME_MISSING", manifest.name, f"{kind} has no metadata.name.")
            for dotted in REQUIRED_PATHS[kind]:
                value = get_path(document, dotted)
                # An empty podSelector is legitimate: it selects every pod, which is what default-deny needs.
                empty_ok = dotted == "spec.podSelector"
                if value is None or (value in ([], {}) and not empty_ok):
                    add("REQUIRED_FIELD", manifest.name, f"{kind} is missing {dotted}.")
            has_default_deny = has_default_deny or _is_default_deny(document)
            _check_kind(kind, document, manifest.name, add)

    if not has_default_deny:
        add("NETWORK_POLICY_DEFAULT_DENY_MISSING", "networkpolicy.yaml", "No default-deny NetworkPolicy selects all pods for Ingress and Egress.")

    return ManifestCheck(
        files=[manifest.name for manifest in files],
        kinds=sorted(kinds),
        findings=findings,
        passed=not findings,
    )


def _check_kind(kind: str, document: dict[str, Any], file: str, add) -> None:
    if kind == "Deployment":
        for container in get_path(document, "spec.template.spec.containers") or []:
            name = container.get("name", "?")
            limits = (container.get("resources") or {}).get("limits") or {}
            requests = (container.get("resources") or {}).get("requests") or {}
            for resource in ("cpu", "memory"):
                if resource not in limits or resource not in requests:
                    add("RESOURCES_MISSING", file, f"Container {name} needs {resource} requests and limits.")
            for probe in ("readinessProbe", "livenessProbe"):
                if not container.get(probe):
                    add("PROBE_MISSING", file, f"Container {name} has no {probe}.")
            security = container.get("securityContext") or {}
            if security.get("runAsNonRoot") is not True:
                add("ROOT_CONTAINER", file, f"Container {name} must set runAsNonRoot: true.")
            if security.get("readOnlyRootFilesystem") is not True:
                add("WRITABLE_ROOT_FS", file, f"Container {name} must set readOnlyRootFilesystem: true.")
            for env in container.get("env") or []:
                if "value" in env and SECRET_NAME_RE.search(str(env.get("name", ""))):
                    add("INLINE_SECRET_VALUE", file, f"Container {name} sets {env.get('name')} inline. Use secretKeyRef.")
    elif kind == "Secret":
        if document.get("data") or document.get("stringData"):
            add("INLINE_SECRET_VALUE", file, "Secret manifests in git must not carry values. Create values out of band.")
    elif kind == "ConfigMap":
        for key in (document.get("data") or {}):
            if SECRET_NAME_RE.search(str(key)):
                add("INLINE_SECRET_VALUE", file, f"ConfigMap key {key} looks secret-like. Move it to a Secret reference.")
    elif kind == "HorizontalPodAutoscaler":
        if (document.get("spec") or {}).get("minReplicas", 0) > (document.get("spec") or {}).get("maxReplicas", 0):
            add("REPLICA_BOUNDS", file, "HPA minReplicas exceeds maxReplicas.")
    elif kind == "PodDisruptionBudget":
        spec = document.get("spec") or {}
        if "minAvailable" not in spec and "maxUnavailable" not in spec:
            add("REQUIRED_FIELD", file, "PodDisruptionBudget needs minAvailable or maxUnavailable.")
