"""Manifest tests: probes, limits, no inline secrets, file-per-kind, default-deny NetworkPolicy, Helm chart and topology."""

import re
import shutil
from pathlib import Path

import yaml

from app.manifests import check_directory, load_manifests
from app.topology import build_topology

BACKEND = Path(__file__).resolve().parents[2]
MANIFESTS = BACKEND.parent / "deploy" / "kubernetes"
CHART = BACKEND.parent / "deploy" / "helm" / "p43-agent-platform"
SECRET_NAME = re.compile(r"(PASSWORD|SECRET|TOKEN|API_KEY|PRIVATE_KEY|CREDENTIAL)", re.I)


def docs_of(kind):
    return [d for m in load_manifests(MANIFESTS) for d in m.documents if d.get("kind") == kind]


def test_every_manifest_file_passes_the_offline_check():
    check = check_directory(MANIFESTS)
    assert check.findings == [] and check.passed


def test_each_file_holds_exactly_one_kind():
    for manifest in load_manifests(MANIFESTS):
        assert len({d["kind"] for d in manifest.documents}) == 1, manifest.name


def test_every_container_has_readiness_and_liveness_probes():
    deployments = docs_of("Deployment")
    assert len(deployments) == 2
    for deployment in deployments:
        for container in deployment["spec"]["template"]["spec"]["containers"]:
            assert container.get("readinessProbe"), container["name"]
            assert container.get("livenessProbe"), container["name"]


def test_every_container_sets_cpu_and_memory_limits():
    for deployment in docs_of("Deployment"):
        for container in deployment["spec"]["template"]["spec"]["containers"]:
            limits = container["resources"]["limits"]
            assert {"cpu", "memory"} <= set(limits), container["name"]


def test_no_inline_secret_values_anywhere_in_the_manifests():
    for manifest in load_manifests(MANIFESTS):
        for document in manifest.documents:
            if document["kind"] == "Secret":
                assert "data" not in document and "stringData" not in document
            for deployment_container in (document.get("spec", {}).get("template", {}).get("spec", {}).get("containers") or []):
                for env in deployment_container.get("env") or []:
                    if SECRET_NAME.search(env["name"]):
                        assert "valueFrom" in env, env["name"]


def test_containers_run_non_root_with_read_only_root_fs():
    for deployment in docs_of("Deployment"):
        for container in deployment["spec"]["template"]["spec"]["containers"]:
            assert container["securityContext"]["runAsNonRoot"] is True
            assert container["securityContext"]["readOnlyRootFilesystem"] is True


def test_network_policy_is_default_deny_for_ingress_and_egress():
    policies = docs_of("NetworkPolicy")
    deny = [p for p in policies if p["spec"]["podSelector"] == {} and "ingress" not in p["spec"] and "egress" not in p["spec"]]
    assert deny, "a default-deny NetworkPolicy must exist"
    assert set(deny[0]["spec"]["policyTypes"]) == {"Ingress", "Egress"}


def test_hpa_and_pdb_are_present_and_consistent():
    hpa = docs_of("HorizontalPodAutoscaler")[0]["spec"]
    assert hpa["minReplicas"] <= hpa["maxReplicas"]
    assert docs_of("PodDisruptionBudget")


def test_ingress_exposes_only_the_ui_service():
    rules = docs_of("Ingress")[0]["spec"]["rules"]
    services = {p["backend"]["service"]["name"] for r in rules for p in r["http"]["paths"]}
    assert services == {"agent-ui"}


def test_checker_catches_an_inline_secret_injected_into_a_copy(tmp_path):
    copied = tmp_path / "manifests"
    shutil.copytree(MANIFESTS, copied)
    deployment = yaml.safe_load_all((copied / "deployment.yaml").read_text())
    text = (copied / "deployment.yaml").read_text().replace(
        "- name: AUTH_KEYS\n              valueFrom:", "- name: AUTH_TOKEN\n              value: leaked-literal\n              valueFrom:", 1
    )
    (copied / "deployment.yaml").write_text(text)
    check = check_directory(copied)
    assert any(f.code == "INLINE_SECRET_VALUE" for f in check.findings)
    assert list(deployment)  # the original document still parses


def test_checker_catches_missing_probe_in_a_copy(tmp_path):
    copied = tmp_path / "manifests"
    shutil.copytree(MANIFESTS, copied)
    text = (copied / "deployment.yaml").read_text()
    (copied / "deployment.yaml").write_text(text.replace("          livenessProbe:", "          unusedProbe:", 1))
    assert any(f.code == "PROBE_MISSING" for f in check_directory(copied).findings)


def test_checker_catches_missing_default_deny(tmp_path):
    copied = tmp_path / "manifests"
    shutil.copytree(MANIFESTS, copied)
    text = (copied / "networkpolicy.yaml").read_text()
    (copied / "networkpolicy.yaml").write_text(text.replace("podSelector: {}\n  policyTypes:\n    - Ingress\n    - Egress\n---", "podSelector:\n    matchLabels:\n      app: none\n  policyTypes:\n    - Ingress\n    - Egress\n---", 1))
    assert any(f.code == "NETWORK_POLICY_DEFAULT_DENY_MISSING" for f in check_directory(copied).findings)


def test_helm_chart_declares_the_required_kinds_and_no_secret_values():
    templates = "\n".join(p.read_text() for p in (CHART / "templates").glob("*.yaml"))
    for kind in ["Deployment", "Service", "Ingress", "HorizontalPodAutoscaler", "PodDisruptionBudget", "NetworkPolicy", "ConfigMap", "Secret"]:
        assert f"kind: {kind}" in templates, kind
    assert "secretKeyRef" in templates
    assert "stringData" not in templates
    values = yaml.safe_load((CHART / "values.yaml").read_text())
    assert values["secrets"]["existingSecret"]
    assert "password" not in str(values).lower()


def test_topology_is_derived_from_manifests_and_says_so():
    topology = build_topology(MANIFESTS)
    assert topology.live_cluster is False
    assert "not a live cluster" in topology.note
    relations = {(e.source, e.target, e.relation) for e in topology.edges}
    assert ("Service/agent-api", "Deployment/agent-api", "routes traffic to") in relations
    assert ("HorizontalPodAutoscaler/agent-api", "Deployment/agent-api", "scales") in relations
    assert any(n.kind == "Pod" for n in topology.nodes)
