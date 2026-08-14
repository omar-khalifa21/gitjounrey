from __future__ import annotations

import time
from collections.abc import Callable
from uuid import uuid4

from .approval import ApprovalAuthority, ApprovalError, plan_hash
from .connector import AutoCadConnector, DocumentSnapshot
from .models import (
    ConnectorMode,
    DocumentFacts,
    Plan,
    Point2D,
    RoomBoundaryRequest,
    Run,
    RunEvent,
    RunState,
    ToolResult,
)
from .planner import create_room_plan
from .retry import classify_connector_error
from .storage import SQLiteRunStore
from .verification import verify_room_boundary


class RunConflictError(RuntimeError):
    pass


_ALLOWED_TRANSITIONS: dict[RunState, set[RunState]] = {
    RunState.CREATED: {RunState.PLANNING, RunState.CANCELLED, RunState.FAILED},
    RunState.PLANNING: {RunState.AWAITING_APPROVAL, RunState.EXECUTING, RunState.FAILED},
    RunState.AWAITING_APPROVAL: {RunState.EXECUTING, RunState.CANCELLED, RunState.FAILED},
    RunState.EXECUTING: {RunState.VERIFYING, RunState.FAILED},
    RunState.VERIFYING: {RunState.SUCCEEDED, RunState.FAILED},
    RunState.FAILED: set(),
    RunState.CANCELLED: set(),
    RunState.SUCCEEDED: set(),
}


class RunService:
    def __init__(
        self,
        connector: AutoCadConnector,
        store: SQLiteRunStore | None = None,
        max_attempts: int = 2,
        tool_timeout_seconds: float = 10.0,
        approval_authority: ApprovalAuthority | None = None,
        planner: Callable[[RoomBoundaryRequest, DocumentFacts], Plan] = create_room_plan,
    ) -> None:
        self.connector = connector
        self.store = store
        self.max_attempts = max_attempts
        self.tool_timeout_seconds = tool_timeout_seconds
        self.approval_authority = approval_authority
        self.planner = planner
        self.runs: dict[str, Run] = {}

    def _persist(self, run: Run) -> None:
        if self.store:
            self.store.save(run)

    def _event(self, run: Run, kind: str, **payload: object) -> None:
        run.events.append(
            RunEvent(len(run.events) + 1, run.state, kind, payload=dict(payload))
        )
        self._persist(run)

    def _transition(self, run: Run, state: RunState, kind: str, **payload: object) -> None:
        if state not in _ALLOWED_TRANSITIONS[run.state]:
            raise RunConflictError(f"illegal transition: {run.state} -> {state}")
        run.state = state
        run.events.append(
            RunEvent(sequence=len(run.events) + 1, state=state, kind=kind, payload=dict(payload))
        )
        self._persist(run)

    def get(self, run_id: str) -> Run | None:
        run = self.runs.get(run_id)
        if run is None and self.store:
            run = self.store.get(run_id)
            if run:
                self.runs[run_id] = run
        return run

    def metrics(self) -> dict[str, object]:
        runs = self.store.list_all() if self.store else list(self.runs.values())
        state_counts = {state.value: 0 for state in RunState}
        policy_denials = 0
        verification_failures = 0
        retries = 0
        tool_calls = 0
        phase_samples: dict[str, list[float]] = {
            "planning_to_execution": [],
            "execution_to_verification": [],
            "verification_to_terminal": [],
        }
        for run in runs:
            state_counts[run.state.value] += 1
            kinds = [event.kind for event in run.events]
            policy_denials += kinds.count("approval.denied")
            retries += kinds.count("tool.retry_scheduled")
            tool_calls += kinds.count("tool.started")
            verification_failures += int(
                run.verification is not None and not run.verification.passed
            )
            event_times = {event.kind: event.occurred_at for event in run.events}
            _append_latency(
                phase_samples["planning_to_execution"],
                event_times.get("planning.started"),
                event_times.get("execution.started"),
            )
            _append_latency(
                phase_samples["execution_to_verification"],
                event_times.get("execution.started"),
                event_times.get("verification.started"),
            )
            terminal_time = next(
                (
                    event.occurred_at
                    for event in reversed(run.events)
                    if event.state in {RunState.SUCCEEDED, RunState.FAILED, RunState.CANCELLED}
                ),
                None,
            )
            _append_latency(
                phase_samples["verification_to_terminal"],
                event_times.get("verification.started"),
                terminal_time,
            )
        try:
            self.connector.inspect_active()
            connector_available = True
        except Exception:
            connector_available = False
        phase_latency_ms = {
            name: round(sum(samples) / len(samples) * 1000, 3) if samples else None
            for name, samples in phase_samples.items()
        }
        return {
            "run_counts_by_state": state_counts,
            "phase_latency_average_ms": phase_latency_ms,
            "tool_calls": tool_calls,
            "retry_counts": retries,
            "policy_denials": policy_denials,
            "verification_failures": verification_failures,
            "connector_available": connector_available,
            "connector_mode": self.connector.mode,
            "tokens": None,
            "estimated_model_cost": None,
        }

    def start_room_boundary(self, request: RoomBoundaryRequest) -> Run:
        run = Run(
            run_id=str(uuid4()),
            state=RunState.CREATED,
            connector_mode=self.connector.mode,
            request=request,
        )
        run.events.append(RunEvent(1, RunState.CREATED, "run.created"))
        self.runs[run.run_id] = run
        self._persist(run)
        self._transition(run, RunState.PLANNING, "planning.started")
        before = self.connector.inspect_active()
        self._event(
            run,
            "document.inspected",
            document_id=before.facts.document_id,
            fingerprint=before.facts.fingerprint,
        )
        run.plan = self.planner(request, before.facts)
        self._persist(run)
        action = run.plan.actions[0]
        if action.requires_approval:
            self._transition(
                run,
                RunState.AWAITING_APPROVAL,
                "approval.required",
                plan_version=run.plan.version,
                risk=action.risk,
            )
            return run
        self._execute(run, before)
        return run

    def cancel(self, run_id: str) -> Run:
        run = self.get(run_id)
        if run is None:
            raise KeyError(run_id)
        if run.state not in {RunState.CREATED, RunState.PLANNING, RunState.AWAITING_APPROVAL}:
            raise RunConflictError(f"cannot cancel run in state {run.state}")
        self._transition(run, RunState.CANCELLED, "run.cancelled")
        return run

    def issue_approval(self, run_id: str) -> dict[str, object]:
        run = self.get(run_id)
        if run is None:
            raise KeyError(run_id)
        if run.state is not RunState.AWAITING_APPROVAL or run.plan is None:
            raise RunConflictError("run is not awaiting approval")
        if self.approval_authority is None:
            raise RunConflictError("approval authority is not configured")
        token = self.approval_authority.issue(run.run_id, run.plan)
        self._event(
            run,
            "approval.issued",
            plan_version=run.plan.version,
            plan_hash=plan_hash(run.plan),
        )
        return {
            "token": token,
            "run_id": run.run_id,
            "plan_version": run.plan.version,
            "plan_hash": plan_hash(run.plan),
        }

    def approve(self, run_id: str, token: str) -> Run:
        run = self.get(run_id)
        if run is None:
            raise KeyError(run_id)
        if run.state is not RunState.AWAITING_APPROVAL or run.plan is None:
            raise RunConflictError("run is not awaiting approval")
        if self.approval_authority is None:
            raise RunConflictError("approval authority is not configured")
        try:
            claims = self.approval_authority.verify(token, run.run_id, run.plan)
        except ApprovalError as error:
            self._event(run, "approval.denied", reason=str(error))
            raise
        self._event(
            run,
            "approval.accepted",
            plan_version=claims.plan_version,
            plan_hash=claims.plan_hash,
        )
        before = self.connector.inspect_active()
        self._execute(run, before)
        return run

    def _execute(self, run: Run, before: DocumentSnapshot) -> None:
        if run.plan is None:
            raise RunConflictError("run has no plan")
        document_id = run.request.expected_document_id
        lease_acquired = not self.store or self.store.acquire_lease(document_id, run.run_id)
        if not lease_acquired:
            run.error = "another run holds the active document lease"
            self._transition(run, RunState.FAILED, "run.failed", code="document_busy")
            return
        try:
            self._transition(run, RunState.EXECUTING, "execution.started")
            operation_id = self._operation_id(run)
            checkpoint = self.connector.create_checkpoint(operation_id)
            self._event(run, "checkpoint.created", checkpoint_id=checkpoint)
            request = run.request
            vertices = self._vertices(request)
            result: ToolResult | None = None
            for attempt in range(1, self.max_attempts + 1):
                try:
                    self._event(run, "tool.started", attempt=attempt, operation_id=operation_id)
                    result = self.connector.create_closed_polyline(
                        operation_id=operation_id,
                        document_id=document_id,
                        expected_fingerprint=request.expected_fingerprint,
                        layer=request.layer,
                        vertices=vertices,
                        checkpoint_id=checkpoint,
                        deadline_monotonic=time.monotonic() + self.tool_timeout_seconds,
                    )
                    break
                except Exception as error:
                    decision = classify_connector_error(error)
                    if not decision.retryable or attempt >= self.max_attempts:
                        raise
                    self._event(
                        run,
                        "tool.retry_scheduled",
                        attempt=attempt,
                        code=decision.code,
                    )
            if result is None:
                raise RuntimeError("connector returned no result")
            self._event(
                run,
                "tool.completed",
                operation_id=operation_id,
                changed_entity_ids=result.changed_entity_ids,
            )
            self._verify_and_finish(run, before, result)
        except Exception as error:
            run.error = str(error)
            self._transition(run, RunState.FAILED, "run.failed", code="execution_error")
        finally:
            if self.store:
                self.store.release_lease(document_id, run.run_id)

    def recover_incomplete_runs(self) -> list[Run]:
        if self.store is None:
            return []
        recovered: list[Run] = []
        for run in self.store.list_nonterminal():
            self.runs[run.run_id] = run
            if run.state not in {RunState.EXECUTING, RunState.VERIFYING} or run.plan is None:
                recovered.append(run)
                continue
            after = self.connector.inspect_active()
            operation_id = self._operation_id(run)
            correlated = [entity for entity in after.entities if entity.operation_id == operation_id]
            if len(correlated) != 1:
                run.error = "restart recovery found no single correlated result; write was not repeated"
                self._transition(run, RunState.FAILED, "recovery.failed", code="manual_review")
                recovered.append(run)
                continue
            if run.state is RunState.EXECUTING:
                self._transition(run, RunState.VERIFYING, "recovery.result_observed")
            entity = correlated[0]
            result = ToolResult(
                operation_id=operation_id,
                changed_entity_ids=(entity.entity_id,),
                post_fingerprint=after.facts.fingerprint,
                connector_mode=ConnectorMode(self.connector.mode),
            )
            before = DocumentSnapshot(run.plan.observed_facts, tuple())
            self._finish_from_snapshot(run, before, after, result)
            recovered.append(run)
        return recovered

    def _verify_and_finish(
        self, run: Run, before: DocumentSnapshot, result: ToolResult
    ) -> None:
        self._transition(run, RunState.VERIFYING, "verification.started")
        self._finish_from_snapshot(run, before, self.connector.inspect_active(), result)

    def _finish_from_snapshot(
        self,
        run: Run,
        before: DocumentSnapshot,
        after: DocumentSnapshot,
        result: ToolResult,
    ) -> None:
        report = verify_room_boundary(
            request=run.request, before=before, after=after, tool_result=result
        )
        run.verification = report
        if report.passed:
            self._transition(run, RunState.SUCCEEDED, "run.succeeded")
        else:
            failed = [assertion.name for assertion in report.assertions if not assertion.passed]
            checkpoint_id = self._checkpoint_id(run)
            rollback_passed = False
            if checkpoint_id:
                restored = self.connector.rollback(checkpoint_id)
                expected = run.plan.observed_facts if run.plan else before.facts
                rollback_passed = (
                    restored.facts.document_id == expected.document_id
                    and restored.facts.fingerprint == expected.fingerprint
                    and restored.facts.entity_count == expected.entity_count
                )
                self._event(
                    run,
                    "rollback.completed" if rollback_passed else "rollback.failed",
                    checkpoint_id=checkpoint_id,
                )
            run.error = (
                f"verification failed: {', '.join(failed)}; "
                f"rollback {'verified' if rollback_passed else 'not verified'}"
            )
            self._transition(
                run,
                RunState.FAILED,
                "run.failed",
                failed_assertions=failed,
                rollback_verified=rollback_passed,
            )

    @staticmethod
    def _operation_id(run: Run) -> str:
        assert run.plan is not None
        return f"{run.run_id}:plan:{run.plan.version}:action:0"

    @staticmethod
    def _checkpoint_id(run: Run) -> str | None:
        for event in reversed(run.events):
            if event.kind == "checkpoint.created":
                value = event.payload.get("checkpoint_id")
                return value if isinstance(value, str) else None
        return None

    @staticmethod
    def _vertices(request: RoomBoundaryRequest) -> tuple[Point2D, ...]:
        return (
            request.origin,
            Point2D(request.origin.x + request.width_mm, request.origin.y),
            Point2D(
                request.origin.x + request.width_mm, request.origin.y + request.depth_mm
            ),
            Point2D(request.origin.x, request.origin.y + request.depth_mm),
        )


def _append_latency(samples: list[float], start: float | None, end: float | None) -> None:
    if start is not None and end is not None and end >= start:
        samples.append(end - start)
