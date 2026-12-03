"""Build the topology diagram from the manifests. It is a picture of the files, not of a running cluster."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from app.contracts import TopologyEdge, TopologyNode, TopologyView
from app.manifests import get_path, load_manifests

NOTE = (
    "This diagram is derived from the manifests in deploy/kubernetes. It is not a live cluster view: "
    "no pods were queried and no cluster was contacted."
)
MAX_DRAWN_PODS = 6


def _matches(selector: dict[str, Any], labels: dict[str, Any]) -> bool:
    return bool(selector) and all(labels.get(key) == value for key, value in selector.items())


def build_topology(directory: Path) -> TopologyView:
    nodes: list[TopologyNode] = []
    edges: list[TopologyEdge] = []
    documents: list[dict[str, Any]] = []
    for manifest in load_manifests(directory):
        documents.extend(manifest.documents)

    deployments: dict[str, dict[str, Any]] = {}
    for doc in documents:
        kind, name = str(doc.get("kind")), str(get_path(doc, "metadata.name"))
        node_id = f"{kind}/{name}"
        detail: dict[str, Any] = {}
        if kind == "Deployment":
            deployments[name] = doc
            containers = get_path(doc, "spec.template.spec.containers") or []
            container = containers[0] if containers else {}
            detail = {
                "replicas": get_path(doc, "spec.replicas") or 1,
                "readinessProbe": bool(container.get("readinessProbe")),
                "livenessProbe": bool(container.get("livenessProbe")),
                "cpuLimit": get_path(container, "resources.limits.cpu") or "",
                "runAsNonRoot": get_path(container, "securityContext.runAsNonRoot") is True,
            }
        elif kind == "Service":
            detail = {"ports": [p.get("port") for p in get_path(doc, "spec.ports") or []]}
        elif kind == "Ingress":
            hosts = [rule.get("host", "") for rule in get_path(doc, "spec.rules") or []]
            detail = {"hosts": hosts, "tls": bool(get_path(doc, "spec.tls"))}
        elif kind == "HorizontalPodAutoscaler":
            detail = {"minReplicas": get_path(doc, "spec.minReplicas"), "maxReplicas": get_path(doc, "spec.maxReplicas")}
        elif kind == "PodDisruptionBudget":
            detail = {"minAvailable": get_path(doc, "spec.minAvailable"), "maxUnavailable": get_path(doc, "spec.maxUnavailable")}
        elif kind == "NetworkPolicy":
            detail = {
                "policyTypes": get_path(doc, "spec.policyTypes") or [],
                "defaultDeny": get_path(doc, "spec.podSelector") == {} and not get_path(doc, "spec.ingress"),
            }
        nodes.append(TopologyNode(id=node_id, kind=kind, name=name, detail=detail))

    for doc in documents:
        kind, name = str(doc.get("kind")), str(get_path(doc, "metadata.name"))
        source = f"{kind}/{name}"
        if kind == "Service":
            selector = get_path(doc, "spec.selector") or {}
            for dep_name, dep in deployments.items():
                labels = get_path(dep, "spec.template.metadata.labels") or {}
                if _matches(selector, labels):
                    edges.append(TopologyEdge(source=source, target=f"Deployment/{dep_name}", relation="routes traffic to"))
        elif kind == "Ingress":
            for rule in get_path(doc, "spec.rules") or []:
                for path in get_path(rule, "http.paths") or []:
                    svc = get_path(path, "backend.service.name")
                    if svc:
                        edges.append(TopologyEdge(source=source, target=f"Service/{svc}", relation="routes host to"))
        elif kind == "HorizontalPodAutoscaler":
            target = get_path(doc, "spec.scaleTargetRef.name")
            if target:
                edges.append(TopologyEdge(source=source, target=f"Deployment/{target}", relation="scales"))
        elif kind == "PodDisruptionBudget":
            selector = get_path(doc, "spec.selector.matchLabels") or {}
            for dep_name, dep in deployments.items():
                if _matches(selector, get_path(dep, "spec.template.metadata.labels") or {}):
                    edges.append(TopologyEdge(source=source, target=f"Deployment/{dep_name}", relation="limits voluntary disruption of"))
        elif kind == "NetworkPolicy":
            selector = get_path(doc, "spec.podSelector.matchLabels") or {}
            if selector:
                for dep_name, dep in deployments.items():
                    if _matches(selector, get_path(dep, "spec.template.metadata.labels") or {}):
                        edges.append(TopologyEdge(source=source, target=f"Deployment/{dep_name}", relation="restricts traffic of"))
            elif get_path(doc, "spec.podSelector") == {}:
                for dep_name in deployments:
                    edges.append(TopologyEdge(source=source, target=f"Deployment/{dep_name}", relation="default-denies"))

    # Pods are drawn as one node per replica (capped), so scaling is visible in the diagram.
    for node in list(nodes):
        if node.kind != "Deployment":
            continue
        replicas = int(node.detail.get("replicas", 1))
        for index in range(min(replicas, MAX_DRAWN_PODS)):
            pod_id = f"Pod/{node.name}-{index}"
            nodes.append(TopologyNode(id=pod_id, kind="Pod", name=f"{node.name}-{index}", detail={"ready": node.detail.get("readinessProbe", False)}))
            edges.append(TopologyEdge(source=node.id, target=pod_id, relation="runs"))

    return TopologyView(note=NOTE, nodes=nodes, edges=edges)
