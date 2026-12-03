"""FastAPI application factory. Run with: uvicorn app.main:create_app --factory"""

from __future__ import annotations

import asyncio
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, PlainTextResponse, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from sqlalchemy import text
from starlette.exceptions import HTTPException as StarletteHTTPException

from app import errors
from app.api import error_response, router
from app.auth import require
from app.cluster import build_cluster
from app.config import API_VERSION, POLICY_VERSION, SERVICE_NAME, SERVICE_VERSION, Principal, Settings
from app.db import create_schema, make_engine, make_session_factory
from app.errors import AppError
from app.services import DeploymentService
from app.telemetry import REQUEST_SECONDS

DESCRIPTION = """
The P43 agent platform API. It plans and rolls out deployments of agent workloads
against a deterministic policy, and it explains the Kubernetes manifests that run it.

**Auth:** send `X-API-Key`. The key maps to a tenant, a caller and scopes. Tenant is never read from the body.

**Errors:** `{"error": {"code", "message"}, "request_id"}`. Codes include VALIDATION_FAILED, UNAUTHENTICATED,
FORBIDDEN, NOT_FOUND, CONFLICT, IDEMPOTENCY_CONFLICT, PLAN_DENIED, DEPENDENCY_TIMEOUT,
DEPENDENCY_UNAVAILABLE and UNKNOWN_REMOTE_OUTCOME.

**Health:** `/health/live` and `/health/ready` need no key. `/metrics` needs `ops.read`.
"""

TAGS = [
    {"name": "deployments", "description": "Plan deployments against policy and list them."},
    {"name": "rollouts", "description": "Apply an allowed plan through the cluster adapter, with deadlines and reconciliation."},
    {"name": "scaling", "description": "Stateless HPA simulation."},
    {"name": "topology", "description": "Diagram and manifest checks derived from deploy/kubernetes."},
    {"name": "knowledge", "description": "Allowlisted source reading for the Code Explained tab."},
    {"name": "observability", "description": "Recent spans from this process."},
]


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    cluster = build_cluster(settings.cluster_adapter)
    engine = make_engine(settings.database_url)
    sessions = make_session_factory(engine)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        await create_schema(engine)
        yield
        await engine.dispose()

    app = FastAPI(
        title="P43 Agent Platform API",
        version=SERVICE_VERSION,
        description=DESCRIPTION,
        openapi_tags=TAGS,
        lifespan=lifespan,
        docs_url="/docs",
        openapi_url="/openapi.json",
    )
    app.state.settings = settings
    app.state.cluster = cluster
    app.state.engine = engine
    app.state.sessions = sessions
    app.state.service = DeploymentService(sessions, cluster, settings)

    @app.middleware("http")
    async def request_context(request: Request, call_next):  # type: ignore[no-untyped-def]
        request_id = request.headers.get("x-request-id") or str(uuid.uuid4())
        request.state.request_id = request_id
        started = time.perf_counter()
        response = await call_next(request)
        route = getattr(request.scope.get("route"), "path", "unmatched")
        REQUEST_SECONDS.labels(route=route, status=str(response.status_code)).observe(time.perf_counter() - started)
        response.headers["x-request-id"] = request_id
        response.headers["cache-control"] = "no-store"
        return response

    @app.exception_handler(AppError)
    async def app_error(request: Request, failure: AppError) -> JSONResponse:
        return error_response(failure.status, failure.code, failure.message, request.state.request_id)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, failure: RequestValidationError) -> JSONResponse:
        first = failure.errors()[0] if failure.errors() else {}
        location = ".".join(str(part) for part in first.get("loc", ())[1:]) or "request"
        message = f"{location}: {first.get('msg', 'invalid value')}"
        return error_response(422, errors.VALIDATION_FAILED, message, request.state.request_id)

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, failure: StarletteHTTPException) -> JSONResponse:
        code = errors.NOT_FOUND if failure.status_code == 404 else errors.INTERNAL
        return error_response(failure.status_code, code, str(failure.detail), request.state.request_id)

    @app.exception_handler(Exception)
    async def unexpected(request: Request, failure: Exception) -> JSONResponse:
        # The message is generic on purpose: exception text can contain internals.
        return error_response(500, errors.INTERNAL, "An unexpected error occurred.", request.state.request_id)

    app.include_router(router)

    @app.get("/health/live", tags=["health"], summary="Liveness", description="The process is running. Kubernetes restarts the pod when this fails.", include_in_schema=True)
    async def live() -> dict[str, str]:
        return {"status": "alive", "service": SERVICE_NAME}

    @app.get("/health/ready", tags=["health"], summary="Readiness", description="The database answers within one second. Kubernetes withholds traffic when this fails.")
    async def ready(request: Request) -> Response:
        try:
            async with request.app.state.sessions() as session:
                await asyncio.wait_for(session.execute(text("select 1")), timeout=1.0)
        except (TimeoutError, Exception):  # noqa: BLE001 - any failure means not ready
            return JSONResponse(status_code=503, content={"status": "not_ready", "reason": "database"})
        return JSONResponse({"status": "ready", "service": SERVICE_NAME, "api_version": API_VERSION, "policy_version": POLICY_VERSION})

    @app.get("/metrics", tags=["observability"], summary="Prometheus metrics", description="Counters and histograms for plans, violations, rollouts, retries and latency.")
    async def metrics(principal: Annotated[Principal, Depends(require("ops.read"))]) -> Response:
        return PlainTextResponse(generate_latest().decode(), media_type=CONTENT_TYPE_LATEST)

    return app
