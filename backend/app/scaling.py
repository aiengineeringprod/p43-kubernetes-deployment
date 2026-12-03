"""Horizontal Pod Autoscaler arithmetic, simulated tick by tick over a declared metric series.

The formula follows the Kubernetes HPA algorithm: desired = ceil(current * observed / target), with a
10 percent tolerance band where the replica count holds. Scale-down is damped by a stabilisation window
that takes the highest recommendation seen in the window, so a brief dip does not shrink the fleet.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

TOLERANCE = 0.10


@dataclass(frozen=True)
class Tick:
    tick: int
    metric_percent: float
    current: int
    recommended: int
    applied: int
    action: str


def recommend(current: int, metric_percent: float, target_percent: int, min_replicas: int, max_replicas: int) -> int:
    """One HPA recommendation, clamped to the replica bounds."""
    if target_percent <= 0:
        raise ValueError("target_percent must be positive")
    ratio = metric_percent / target_percent
    desired = current if abs(ratio - 1.0) <= TOLERANCE else math.ceil(current * ratio)
    return max(min_replicas, min(max_replicas, desired))


def simulate(
    metrics: list[float],
    *,
    start_replicas: int,
    min_replicas: int,
    max_replicas: int,
    target_percent: int,
    stabilization_ticks: int = 3,
) -> list[Tick]:
    if not min_replicas <= start_replicas <= max_replicas:
        raise ValueError("start_replicas must sit between min_replicas and max_replicas")
    if stabilization_ticks < 1:
        raise ValueError("stabilization_ticks must be at least 1")

    ticks: list[Tick] = []
    current = start_replicas
    recent: list[int] = []
    for index, metric in enumerate(metrics):
        raw = recommend(current, metric, target_percent, min_replicas, max_replicas)
        recent = (recent + [raw])[-stabilization_ticks:]
        if raw >= current:
            applied = raw  # scale up immediately
        else:
            applied = max(recent)  # scale down only when the whole window agrees
        action = "hold" if applied == current else ("scale_up" if applied > current else "scale_down")
        ticks.append(Tick(index, float(metric), current, raw, applied, action))
        current = applied
    return ticks
