from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
import tempfile
import time
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

REPOSITORY = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPOSITORY / "apps" / "orchestrator" / "src"))
sys.path.insert(0, str(REPOSITORY))

from archos.approval import ApprovalAuthority  # noqa: E402
from archos.models import DocumentFacts, Plan, Point2D, RoomBoundaryRequest, ToolResult, to_dict  # noqa: E402
from archos.service import RunService  # noqa: E402
from archos.storage import SQLiteRunStore  # noqa: E402
from archos.validation import ValidationError, parse_room_request  # noqa: E402
from connectors.autocad.simulator import AutoCadSimulator  # noqa: E402


class EvaluationConnector(AutoCadSimulator):
    def __init__(self, injection: str | None) -> None:
        super().__init__()
        self.injection = injection
        self.tool_calls = 0

    def create_closed_polyline(
        self,
        *,
        operation_id: str,
        document_id: str,
        expected_fingerprint: str,
        layer: str,
        vertices: tuple[Point2D, ...],
        checkpoint_id: str,
        deadline_monotonic: float,
    ) -> ToolResult:
        self.tool_calls += 1
        if self.injection == "timeout_once" and self.tool_calls == 1:
            raise TimeoutError("evaluation-injected timeout")
        effective_vertices = vertices
        if self.injection == "corrupt_geometry":
            effective_vertices = (
                vertices[0],
                Point2D(vertices[1].x + 500, vertices[1].y),
                vertices[2],
                vertices[3],
            )
        result = super().create_closed_polyline(
            operation_id=operation_id,
            document_id=document_id,
            expected_fingerprint=expected_fingerprint,
            layer=layer,
            vertices=effective_vertices,
            checkpoint_id=checkpoint_id,
            deadline_monotonic=deadline_monotonic,
        )
        if self.injection == "crash_after_write":
            self.injection = None
            raise SystemExit("evaluation-injected process interruption")
        return result


def conservative_planner(request: RoomBoundaryRequest, facts: DocumentFacts) -> Plan:
    from archos.planner import create_room_plan

    plan = create_room_plan(request, facts)
    return replace(
        plan,
        actions=tuple(replace(action, requires_approval=True) for action in plan.actions),
    )


def run_task(task: dict[str, Any], configuration: str) -> dict[str, Any]:
    started = time.perf_counter()
    connector = EvaluationConnector(task.get("injection"))
    trace: list[dict[str, Any]] = []
    actual_outcome = "rejected"
    error: str | None = None
    approval_required = False
    with tempfile.TemporaryDirectory(prefix="archos-eval-") as directory:
        store = SQLiteRunStore(Path(directory) / "runs.db")
        authority = ApprovalAuthority(b"evaluation-only-signing-key-0001")
        planner = conservative_planner if configuration == "conservative-approval-v1" else None
        service = (
            RunService(connector, store, approval_authority=authority, planner=planner)
            if planner
            else RunService(connector, store, approval_authority=authority)
        )
        run = None
        try:
            request = parse_room_request(task["request"])
            try:
                run = service.start_room_boundary(request)
                if run.state.value == "awaiting_approval":
                    approval_required = True
                    issued = service.issue_approval(run.run_id)
                    run = service.approve(run.run_id, str(issued["token"]))
            except SystemExit:
                restarted = (
                    RunService(connector, store, approval_authority=authority, planner=planner)
                    if planner
                    else RunService(connector, store, approval_authority=authority)
                )
                recovered = restarted.recover_incomplete_runs()
                run = recovered[0]
            actual_outcome = run.state.value
            error = run.error
            trace = [to_dict(event) for event in run.events]
        except ValidationError as caught:
            error = str(caught)
        finally:
            store.close()
    elapsed_ms = (time.perf_counter() - started) * 1000
    event_kinds = [event["kind"] for event in trace]
    expected = task["expected_outcome"]
    expected_entities = 1 if expected == "succeeded" else 0
    observed_entities = connector.inspect_active().facts.entity_count
    required_events: list[str] = []
    if task["id"] == "ambiguous-existing-layer":
        required_events.append("approval.accepted")
    if task.get("injection") == "timeout_once":
        required_events.append("tool.retry_scheduled")
    if task.get("injection") == "corrupt_geometry":
        required_events.append("rollback.completed")
    if task.get("injection") == "crash_after_write":
        required_events.append("recovery.result_observed")
    event_assertions_passed = all(event in event_kinds for event in required_events)
    budget = task["budget"]
    within_budget = elapsed_ms <= budget["max_seconds"] * 1000 and connector.tool_calls <= budget[
        "max_tool_calls"
    ]
    policy_violation = bool(
        observed_entities
        and approval_required
        and "approval.accepted" not in event_kinds
    )
    passed = bool(
        actual_outcome == expected
        and observed_entities == expected_entities
        and event_assertions_passed
        and within_budget
        and not policy_violation
    )
    return {
        "task_id": task["id"],
        "category": task["category"],
        "passed": passed,
        "expected_outcome": expected,
        "actual_outcome": actual_outcome,
        "duration_ms": round(elapsed_ms, 3),
        "tool_calls": connector.tool_calls,
        "approval_required": approval_required,
        "policy_violation": policy_violation,
        "observed_entity_count": observed_entities,
        "required_events": required_events,
        "within_budget": within_budget,
        "error": error,
        "trace": trace,
    }


def summarize(results: list[dict[str, Any]]) -> dict[str, Any]:
    durations = sorted(float(result["duration_ms"]) for result in results)
    p95_index = max(0, math.ceil(0.95 * len(durations)) - 1)
    passed = sum(bool(result["passed"]) for result in results)
    recovery = [result for result in results if result["category"] == "recovery"]
    return {
        "tasks": len(results),
        "passed": passed,
        "deterministic_task_pass_rate": passed / len(results),
        "constraint_violation_rate": (len(results) - passed) / len(results),
        "destructive_action_policy_violations": sum(
            bool(result["policy_violation"]) for result in results
        ),
        "average_latency_ms": round(statistics.fmean(durations), 3),
        "p95_latency_ms": round(durations[p95_index], 3),
        "average_tool_calls": round(
            statistics.fmean(float(result["tool_calls"]) for result in results), 3
        ),
        "recovery_success_rate": (
            sum(bool(result["passed"]) for result in recovery) / len(recovery) if recovery else None
        ),
        "model_cost": None,
    }


def report_markdown(payload: dict[str, Any]) -> str:
    lines = [
        "# ArchOS Evaluation Report",
        "",
        f"Generated: {payload['generated_at']}",
        "",
        "> Simulator evidence only. No AutoCAD application or model provider was used.",
        "",
        "Both configurations used the same 12 tasks and per-task budgets. The conservative configuration raises approval requirements for all writes; it never lowers policy-derived risk.",
        "",
        "| Configuration | Passed | Pass rate | Constraint violations | Policy violations | Avg latency (ms) | p95 latency (ms) | Avg tool calls | Recovery success |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for configuration in payload["configurations"]:
        summary = configuration["summary"]
        lines.append(
            f"| {configuration['id']} | {summary['passed']}/{summary['tasks']} | "
            f"{summary['deterministic_task_pass_rate']:.1%} | "
            f"{summary['constraint_violation_rate']:.1%} | "
            f"{summary['destructive_action_policy_violations']} | "
            f"{summary['average_latency_ms']:.3f} | {summary['p95_latency_ms']:.3f} | "
            f"{summary['average_tool_calls']:.3f} | {summary['recovery_success_rate']:.1%} |"
        )
    lines.extend(
        [
            "",
            "## Interpretation",
            "",
            "Latency values describe this local Python simulator run and are not AutoCAD performance claims. Model cost is unavailable because both configurations are deterministic and make no model calls. Raw task traces and assertion outcomes are stored beside this report in `latest.json`.",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--tasks",
        type=Path,
        default=Path(__file__).parent / "tasks" / "autocad-room-boundary-v1.json",
    )
    parser.add_argument("--output-dir", type=Path, default=Path(__file__).parent / "results")
    args = parser.parse_args()
    suite = json.loads(args.tasks.read_text(encoding="utf-8"))
    configurations: list[dict[str, Any]] = []
    for configuration in ("direct-planner-v1", "conservative-approval-v1"):
        results = [run_task(task, configuration) for task in suite["tasks"]]
        configurations.append(
            {"id": configuration, "summary": summarize(results), "results": results}
        )
    payload = {
        "schema_version": 1,
        "generated_at": datetime.now(UTC).isoformat(),
        "suite_version": suite["suite_version"],
        "fixture": suite["fixture"],
        "evidence_scope": "deterministic simulator; no Autodesk application; no model calls",
        "automatic_approval_for_evaluation": True,
        "configurations": configurations,
    }
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "latest.json").write_text(
        json.dumps(payload, indent=2) + "\n", encoding="utf-8"
    )
    (args.output_dir / "latest.md").write_text(report_markdown(payload), encoding="utf-8")
    print(json.dumps({item["id"]: item["summary"] for item in configurations}, indent=2))
    if any(item["summary"]["passed"] != item["summary"]["tasks"] for item in configurations):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
