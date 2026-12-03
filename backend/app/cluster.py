"""Cluster adapter boundary. Only the in-memory fixture is implemented; a live Kubernetes client is deferred.

The fixture scripts the failure modes the PRD asks us to demonstrate: a deadline hit before any write,
a write that lands but whose acknowledgement is lost (an unknown remote outcome), and transient read errors
that the bounded read retry absorbs.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass

FIXTURE_SCENARIOS = ("applied", "timeout_before_apply", "timeout_after_apply", "transient_read_error")
# A scripted hang. The service's deadline cancels it long before it returns.
HANG_SECONDS = 10.0
TRANSIENT_READ_FAILURES = 2


class TransientReadError(Exception):
    """A read failed in a way that is safe to retry."""


@dataclass
class WriteProgress:
    """Set to True the moment a write has landed, so a later timeout can be classified correctly."""

    wrote: bool = False


class FixtureCluster:
    def __init__(self) -> None:
        self.objects: dict[str, int] = {}

    async def read_state(self, key: str, scenario: str, attempt: int) -> int | None:
        if scenario == "transient_read_error" and attempt < TRANSIENT_READ_FAILURES:
            raise TransientReadError("scripted transient read failure")
        return self.objects.get(key)

    async def write(self, key: str, version: int, scenario: str, progress: WriteProgress) -> None:
        if scenario == "timeout_before_apply":
            await asyncio.sleep(HANG_SECONDS)  # cancelled by the deadline; nothing is written
        self.objects[key] = version
        progress.wrote = True
        if scenario == "timeout_after_apply":
            await asyncio.sleep(HANG_SECONDS)  # the write landed, but the acknowledgement never returns


def build_cluster(adapter: str) -> FixtureCluster:
    if adapter != "fixture":
        raise RuntimeError("Only CLUSTER_ADAPTER=fixture is implemented. A live Kubernetes adapter is deferred.")
    return FixtureCluster()
