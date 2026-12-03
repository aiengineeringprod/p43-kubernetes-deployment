# ADR 0002: One Kubernetes kind per file, with an offline Python check

## Status
Accepted.

## Context
The PRD asks for one file per manifest kind, and for validation with kubeconform or `kubectl --dry-run=client` if available.
Neither kubeconform nor helm is installed here. kubectl client dry-run still needs API discovery from a reachable server,
and none is available, so it fails offline.

## Decision
- Keep each kind in its own file (for example `deployment.yaml`, `networkpolicy.yaml`). Where a kind needs several
  objects (two Deployments, five NetworkPolicies), they share the kind's file.
- Add `app/manifests.py`: a Python schema and policy check. It verifies apiVersion, required fields, probes, resource
  limits, non-root and read-only settings, no inline secret values, and the default-deny NetworkPolicy.
- Mirror the manifests in a Helm chart, with a test that checks the same kinds and that no values appear in templates.

## Consequences
- The check is not kubeconform. It does not know every field of every API version. It catches the gaps the PRD names.
- Run kubeconform or `kubectl apply --dry-run=server` against a real cluster before relying on the manifests.
