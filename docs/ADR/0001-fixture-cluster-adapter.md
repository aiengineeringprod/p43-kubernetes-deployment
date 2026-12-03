# ADR 0001: An in-memory cluster adapter, with the live client deferred

## Status
Accepted for this project.

## Context
The PRD asks for rollouts with timeouts, retries and unknown outcomes. Those behaviours need a cluster to be
exercised. This workspace has no reachable cluster and no Azure access, and a live cluster would make tests
non-repeatable.

## Decision
Put every cluster call behind `app/cluster.py`. Implement only `FixtureCluster`, an in-memory store with scripted
failure modes: a deadline before the write, a write whose acknowledgement is lost, and transient reads. The service
layer, not the adapter, owns the deadline, the retry bound and the outcome classification. `build_cluster` refuses any
adapter name other than `fixture`.

## Consequences
- The failure semantics are testable and repeatable, and the tests cover them.
- The API cannot change a real cluster. The docs and UI say so.
- A future live adapter (for example the Kubernetes Python client, server-side apply) can be added behind the same interface
  without changing the outcome rules.
