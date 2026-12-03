"""Versioned REST routes under /api/v1. Every route states its required scope; the default is deny."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Header, Path, Query, Request
from fastapi.responses import JSONResponse

from app import errors
from app.auth import require
from app.cluster import FixtureCluster
from app.config import POLICY_VERSION, Principal, Settings
from app.contracts import (
    ManifestCheck,
    PlanList,
    PlanRequest,
    PlanView,
    RolloutList,
    RolloutRequest,
    RolloutView,
    ScalingSimRequest,
    ScalingSimResponse,
    ScalingTick,
    SourceView,
    SpanList,
    SpanView,
    TopologyView,
)
from app.errors import AppError
from app.manifests import check_directory
from app.scaling import simulate
from app.services import DeploymentService
from app.source import read_module
from app.telemetry import SPAN_EXPORTER
from app.topology import build_topology

router = APIRouter(prefix="/api/v1")

IdempotencyKey = Annotated[
    str | None,
    Header(alias="Idempotency-Key", max_length=128, description="Replays the stored result for the same key and body. Reusing a key with a different body is a conflict."),
]
PlanId = Annotated[str, Path(min_length=36, max_length=36, description="Plan UUID.")]


def service_of(request: Request) -> DeploymentService:
    return request.app.state.service


def settings_of(request: Request) -> Settings:
    return request.app.state.settings


def _request_id(request: Request) -> str:
    return request.state.request_id


@router.post(
    "/deployments/plans",
    tags=["deployments"],
    status_code=201,
    summary="Plan a deployment against policy",
    description="Validates a versioned deployment spec, evaluates the deterministic policy, and records the plan with its violations. Tenant comes from the API key. Send Idempotency-Key to make the request replay-safe.",
    response_model=PlanView,
    responses={401: {"description": "Missing or unknown API key"}, 403: {"description": "Key lacks deployments.write"}, 409: {"description": "Idempotency-Key reused with a different body"}},
)
async def create_plan(
    request: Request,
    body: PlanRequest,
    principal: Annotated[Principal, Depends(require("deployments.write"))],
    idempotency_key: IdempotencyKey = None,
) -> PlanView:
    return await service_of(request).plan(principal, body, _request_id(request), idempotency_key)


@router.get(
    "/deployments/plans",
    tags=["deployments"],
    summary="List this tenant's plans",
    description="Returns the most recent plans for the caller's tenant only.",
    response_model=PlanList,
)
async def list_plans(
    request: Request,
    principal: Annotated[Principal, Depends(require("deployments.read"))],
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> PlanList:
    return PlanList(items=await service_of(request).list_plans(principal, limit))


@router.get(
    "/deployments/plans/{plan_id}",
    tags=["deployments"],
    summary="Get one plan",
    description="Returns a plan owned by the caller's tenant. Another tenant's plan is reported as not found.",
    response_model=PlanView,
    responses={404: {"description": "No such plan for this tenant"}},
)
async def get_plan(
    request: Request,
    plan_id: PlanId,
    principal: Annotated[Principal, Depends(require("deployments.read"))],
) -> PlanView:
    return await service_of(request).get_plan(principal, plan_id)


@router.post(
    "/deployments/plans/{plan_id}/rollouts",
    tags=["rollouts"],
    status_code=201,
    summary="Roll out an allowed plan through the cluster adapter",
    description="Reads current state with bounded retries, then writes once. The write is never retried. An acknowledgement lost after a write is reported as outcome unknown with code UNKNOWN_REMOTE_OUTCOME. Idempotency-Key is required.",
    response_model=RolloutView,
    responses={409: {"description": "Plan denied by policy, or key reuse conflict"}},
)
async def create_rollout(
    request: Request,
    plan_id: PlanId,
    body: RolloutRequest,
    principal: Annotated[Principal, Depends(require("deployments.apply"))],
    idempotency_key: IdempotencyKey = None,
) -> RolloutView:
    if not idempotency_key:
        raise AppError(400, errors.VALIDATION_FAILED, "Idempotency-Key is required for rollouts.")
    return await service_of(request).rollout(principal, plan_id, body, _request_id(request), idempotency_key)


@router.get(
    "/deployments/plans/{plan_id}/rollouts",
    tags=["rollouts"],
    summary="List rollout attempts for a plan",
    description="Use this to reconcile an unknown outcome: it shows every attempt, newest first.",
    response_model=RolloutList,
)
async def list_rollouts(
    request: Request,
    plan_id: PlanId,
    principal: Annotated[Principal, Depends(require("deployments.read"))],
) -> RolloutList:
    return RolloutList(items=await service_of(request).list_rollouts(principal, plan_id))


@router.post(
    "/scaling/simulations",
    tags=["scaling"],
    summary="Simulate HPA decisions over a metric series",
    description="Pure, stateless simulation of the Kubernetes HPA formula with a scale-down stabilisation window. Use it to check min, max and target choices before applying them.",
    response_model=ScalingSimResponse,
)
async def simulate_scaling(
    body: ScalingSimRequest,
    principal: Annotated[Principal, Depends(require("deployments.read"))],
) -> ScalingSimResponse:
    try:
        ticks = simulate(
            body.metrics,
            start_replicas=body.start_replicas,
            min_replicas=body.min_replicas,
            max_replicas=body.max_replicas,
            target_percent=body.cpu_target_percent,
            stabilization_ticks=body.stabilization_ticks,
        )
    except ValueError as failure:
        raise AppError(422, errors.VALIDATION_FAILED, str(failure)) from failure
    final = ticks[-1].applied if ticks else body.start_replicas
    return ScalingSimResponse(
        policy_version=POLICY_VERSION,
        ticks=[ScalingTick(**tick.__dict__) for tick in ticks],
        final_replicas=final,
    )


@router.get(
    "/topology",
    tags=["topology"],
    summary="Topology diagram derived from the manifests",
    description="Nodes and edges for the UI diagram. Derived from the files in deploy/kubernetes; no cluster is contacted.",
    response_model=TopologyView,
)
async def get_topology(
    request: Request,
    principal: Annotated[Principal, Depends(require("deployments.read"))],
) -> TopologyView:
    return build_topology(settings_of(request).manifest_dir)


@router.get(
    "/manifests/check",
    tags=["topology"],
    summary="Run the offline manifest checks",
    description="Checks probes, limits, secret references, the default-deny NetworkPolicy and file layout in deploy/kubernetes.",
    response_model=ManifestCheck,
)
async def check_manifests(
    request: Request,
    principal: Annotated[Principal, Depends(require("deployments.read"))],
) -> ManifestCheck:
    return check_directory(settings_of(request).manifest_dir)


@router.get(
    "/source/{module}",
    tags=["knowledge"],
    summary="Read one allowlisted source module",
    description="Returns the source of a named backend module for the Code Explained tab. Unlisted names return 404.",
    response_model=SourceView,
    responses={404: {"description": "Module is not on the allowlist"}},
)
async def get_source(
    module: Annotated[str, Path(min_length=1, max_length=32)],
    principal: Annotated[Principal, Depends(require("deployments.read"))],
) -> SourceView:
    try:
        relative, content = read_module(module)
    except KeyError as failure:
        raise AppError(404, errors.NOT_FOUND, "That module is not on the source allowlist.") from failure
    return SourceView(module=module, path=relative, language="python", lines=content.count("\n") + 1, content=content)


@router.get(
    "/observability/traces",
    tags=["observability"],
    summary="Recent spans from this process",
    description="Spans for ingress, policy, persistence and rollout steps. Attributes never include secrets or raw tenant IDs.",
    response_model=SpanList,
)
async def list_traces(
    principal: Annotated[Principal, Depends(require("ops.read"))],
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> SpanList:
    spans = SPAN_EXPORTER.get_finished_spans()[-limit:]
    items = [
        SpanView(
            name=item.name,
            trace_id=format(item.context.trace_id, "032x"),
            span_id=format(item.context.span_id, "016x"),
            duration_ms=round((item.end_time - item.start_time) / 1_000_000, 3) if item.end_time and item.start_time else 0.0,
            attributes={k: v for k, v in (item.attributes or {}).items() if isinstance(v, (str, int, float, bool))},
        )
        for item in spans
    ]
    return SpanList(items=items)


def cluster_of(request: Request) -> FixtureCluster:
    return request.app.state.cluster


def error_response(status: int, code: str, message: str, request_id: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": {"code": code, "message": message}, "request_id": request_id})
