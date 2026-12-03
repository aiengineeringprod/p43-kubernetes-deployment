"""Traces and metrics. Spans stay in memory for the ops endpoint; Prometheus counters back /metrics."""

from __future__ import annotations

from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from prometheus_client import Counter, Histogram

SPAN_EXPORTER = InMemorySpanExporter()
_provider = TracerProvider()
_provider.add_span_processor(SimpleSpanProcessor(SPAN_EXPORTER))
TRACER = _provider.get_tracer("p43-agent-platform")

PLANS = Counter("p43_plans_total", "Deployment plans evaluated, by decision.", ["decision"])
POLICY_VIOLATIONS = Counter("p43_policy_violations_total", "Policy violations raised, by code.", ["code"])
ROLLOUTS = Counter("p43_rollouts_total", "Rollout attempts, by outcome.", ["outcome"])
CLUSTER_RETRIES = Counter("p43_cluster_read_retries_total", "Bounded read retries against the cluster adapter.")
REQUEST_SECONDS = Histogram("p43_request_seconds", "HTTP request latency by route template.", ["route", "status"])


def span(name: str):
    """Start a span. Use as a context manager; attributes must never carry secrets or raw tenant IDs."""
    return TRACER.start_as_current_span(name)


__all__ = ["trace", "span", "SPAN_EXPORTER", "PLANS", "POLICY_VIOLATIONS", "ROLLOUTS", "CLUSTER_RETRIES", "REQUEST_SECONDS"]
