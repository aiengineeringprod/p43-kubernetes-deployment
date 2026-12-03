"""Use cases: plan a deployment against policy, record it, and roll it out through the cluster adapter.

Every mutation is idempotent when an Idempotency-Key is sent, tenant-scoped, and audited in the same
transaction. Reads are retried a bounded number of times; a write is never retried, and a write whose
acknowledgement is lost is reported as an unknown remote outcome for reconciliation.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app import errors
from app.cluster import FixtureCluster, TransientReadError, WriteProgress
from app.config import POLICY_VERSION, Principal, Settings
from app.contracts import DeploymentSpec, PlanRequest, PlanView, RolloutRequest, RolloutView, Violation
from app.db import AuditRow, PlanRow, RolloutRow
from app.errors import AppError
from app.policy import decide, evaluate
from app.telemetry import CLUSTER_RETRIES, PLANS, POLICY_VIOLATIONS, ROLLOUTS, span

READ_BACKOFF_SECONDS = 0.01


@dataclass(frozen=True)
class ApplyResult:
    outcome: str
    error_code: str | None
    read_attempts: int
    wrote: bool
    detail: str


def _digest(payload: Any) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()


def _actor(caller: str) -> str:
    return hashlib.sha256(caller.encode()).hexdigest()[:16]


def _plan_view(row: PlanRow, request_id: str | None = None) -> PlanView:
    return PlanView(
        plan_id=row.id,
        policy_version=row.policy_version,
        decision=row.decision,  # type: ignore[arg-type]
        service=row.service,
        namespace=row.namespace,
        replicas=row.replicas,
        caller=row.caller,
        purpose=row.purpose,
        correlation_id=row.correlation_id,
        violations=[Violation(**item) for item in row.violations_json],
        request_id=row.request_id if request_id is None else request_id,
        created_at=_aware(row.created_at),
    )


def _rollout_view(row: RolloutRow) -> RolloutView:
    return RolloutView(
        rollout_id=row.id,
        plan_id=row.plan_id,
        outcome=row.outcome,  # type: ignore[arg-type]
        error_code=row.error_code,
        scenario=row.scenario,
        read_attempts=row.read_attempts,
        wrote=row.wrote,
        deadline_ms=row.deadline_ms,
        detail=row.detail,
        request_id=row.request_id,
        created_at=_aware(row.created_at),
    )


def _aware(value: datetime | None) -> datetime:
    return value if value is not None else datetime.now().astimezone()


class DeploymentService:
    def __init__(self, sessions: async_sessionmaker[AsyncSession], cluster: FixtureCluster, settings: Settings) -> None:
        self.sessions = sessions
        self.cluster = cluster
        self.settings = settings

    # ---- plans -------------------------------------------------------------------------------

    async def plan(self, principal: Principal, request: PlanRequest, request_id: str, idempotency_key: str | None) -> PlanView:
        body_hash = _digest(request.model_dump(mode="json"))
        async with self.sessions() as session:
            if idempotency_key:
                existing = await self._find_by_key(session, PlanRow, principal.tenant_id, idempotency_key)
                if existing is not None:
                    if existing.request_hash != body_hash:
                        raise AppError(409, errors.IDEMPOTENCY_CONFLICT, "This Idempotency-Key was used with a different request.")
                    return _plan_view(existing)

            spec: DeploymentSpec = request.spec
            with span("policy.evaluate") as policy_span:
                violations = evaluate(spec, self.settings.max_policy_replicas)
                decision = decide(violations)
                policy_span.set_attribute("policy.decision", decision)
                policy_span.set_attribute("policy.violations", len(violations))
            for violation in violations:
                POLICY_VIOLATIONS.labels(code=violation.code).inc()

            row = PlanRow(
                id=str(uuid.uuid4()),
                tenant_id=principal.tenant_id,
                caller=principal.caller,
                purpose=request.purpose,
                correlation_id=request.correlation_id,
                service=spec.service,
                namespace=spec.namespace,
                replicas=spec.replicas,
                spec_json=request.model_dump(mode="json")["spec"],
                decision=decision,
                violations_json=[v.model_dump() for v in violations],
                policy_version=POLICY_VERSION,
                request_id=request_id,
                idempotency_key=idempotency_key,
                request_hash=body_hash,
                created_at=datetime.now(UTC),
            )
            session.add(row)
            session.add(self._audit(principal, "deployment.plan", f"plan/{row.id}", decision, request_id))
            with span("persistence.commit"):
                await self._commit(session, "An identical Idempotency-Key request is already in progress.")
            PLANS.labels(decision=decision).inc()
            return _plan_view(row)

    async def list_plans(self, principal: Principal, limit: int = 50) -> list[PlanView]:
        async with self.sessions() as session:
            rows = await session.scalars(
                select(PlanRow).where(PlanRow.tenant_id == principal.tenant_id).order_by(PlanRow.created_at.desc()).limit(limit)
            )
            return [_plan_view(row) for row in rows]

    async def get_plan(self, principal: Principal, plan_id: str) -> PlanView:
        async with self.sessions() as session:
            row = await self._tenant_plan(session, principal, plan_id)
            return _plan_view(row)

    # ---- rollouts ----------------------------------------------------------------------------

    async def rollout(
        self, principal: Principal, plan_id: str, body: RolloutRequest, request_id: str, idempotency_key: str
    ) -> RolloutView:
        body_hash = _digest({"plan_id": plan_id, "body": body.model_dump(mode="json")})
        async with self.sessions() as session:
            plan = await self._tenant_plan(session, principal, plan_id)
            existing = await self._find_by_key(session, RolloutRow, principal.tenant_id, idempotency_key)
            if existing is not None:
                if existing.request_hash != body_hash:
                    raise AppError(409, errors.IDEMPOTENCY_CONFLICT, "This Idempotency-Key was used with a different request.")
                return _rollout_view(existing)
            if plan.decision != "allow":
                raise AppError(409, errors.PLAN_DENIED, "The plan was denied by policy. Fix its violations and plan again.")
            spec = DeploymentSpec.model_validate(plan.spec_json)
            namespace, service = plan.namespace, plan.service
            plan_row_id = plan.id

        key = f"{principal.tenant_id}/{namespace}/{service}"
        result = await self._apply(key, spec, body.fixture_scenario)
        ROLLOUTS.labels(outcome=result.outcome).inc()

        async with self.sessions() as session:
            row = RolloutRow(
                id=str(uuid.uuid4()),
                tenant_id=principal.tenant_id,
                plan_id=plan_row_id,
                outcome=result.outcome,
                error_code=result.error_code,
                scenario=body.fixture_scenario,
                read_attempts=result.read_attempts,
                wrote=result.wrote,
                deadline_ms=spec.deadline_ms,
                detail=result.detail,
                request_id=request_id,
                idempotency_key=idempotency_key,
                request_hash=body_hash,
                created_at=datetime.now(UTC),
            )
            session.add(row)
            session.add(self._audit(principal, "deployment.rollout", f"plan/{plan_row_id}", result.outcome, request_id))
            with span("persistence.commit"):
                await self._commit(session, "An identical Idempotency-Key request is already in progress.")
            return _rollout_view(row)

    async def list_rollouts(self, principal: Principal, plan_id: str) -> list[RolloutView]:
        async with self.sessions() as session:
            await self._tenant_plan(session, principal, plan_id)
            rows = await session.scalars(
                select(RolloutRow)
                .where(RolloutRow.tenant_id == principal.tenant_id, RolloutRow.plan_id == plan_id)
                .order_by(RolloutRow.created_at.desc())
            )
            return [_rollout_view(row) for row in rows]

    async def _apply(self, key: str, spec: DeploymentSpec, scenario: str) -> ApplyResult:
        deadline_seconds = spec.deadline_ms / 1000
        progress = WriteProgress()
        reads = 0

        async def run() -> None:
            nonlocal reads
            version: int | None = None
            for attempt in range(self.settings.read_retries + 1):
                reads = attempt + 1
                with span("rollout.read_state") as read_span:
                    read_span.set_attribute("rollout.attempt", reads)
                    try:
                        version = await self.cluster.read_state(key, scenario, attempt)
                        break
                    except TransientReadError:
                        if attempt == self.settings.read_retries:
                            raise
                        CLUSTER_RETRIES.inc()
                        await asyncio.sleep(READ_BACKOFF_SECONDS)
            with span("rollout.write") as write_span:
                write_span.set_attribute("rollout.retried", False)  # writes are never retried
                await self.cluster.write(key, (version or 0) + 1, scenario, progress)

        try:
            await asyncio.wait_for(run(), timeout=deadline_seconds)
        except TimeoutError:
            if progress.wrote:
                return ApplyResult(
                    "unknown", errors.UNKNOWN_REMOTE_OUTCOME, reads, True,
                    "The write landed but its acknowledgement missed the deadline. Not retried; reconcile by reading state.",
                )
            return ApplyResult("failed", errors.DEPENDENCY_TIMEOUT, reads, False, "Deadline reached before any write. Nothing changed.")
        except TransientReadError:
            return ApplyResult("failed", errors.DEPENDENCY_UNAVAILABLE, reads, False, "Read retries exhausted before any write.")
        return ApplyResult("applied", None, reads, True, "Applied within the deadline.")

    # ---- helpers -----------------------------------------------------------------------------

    async def _tenant_plan(self, session: AsyncSession, principal: Principal, plan_id: str) -> PlanRow:
        # A plan owned by another tenant is reported as not found, so existence is not leaked.
        row = await session.scalar(select(PlanRow).where(PlanRow.id == plan_id, PlanRow.tenant_id == principal.tenant_id))
        if row is None:
            raise AppError(404, errors.NOT_FOUND, "No plan with that ID exists for this tenant.")
        return row

    async def _find_by_key(self, session: AsyncSession, model: type, tenant_id: str, key: str) -> Any:
        return await session.scalar(select(model).where(model.tenant_id == tenant_id, model.idempotency_key == key))

    async def _commit(self, session: AsyncSession, conflict_message: str) -> None:
        try:
            await session.commit()
        except IntegrityError as failure:
            await session.rollback()
            raise AppError(409, errors.IDEMPOTENCY_CONFLICT, conflict_message) from failure

    def _audit(self, principal: Principal, action: str, resource: str, outcome: str, request_id: str) -> AuditRow:
        return AuditRow(
            tenant_id=principal.tenant_id,
            actor_hash=_actor(principal.caller),
            action=action,
            resource=resource,
            policy_version=POLICY_VERSION,
            outcome=outcome,
            request_id=request_id,
        )
