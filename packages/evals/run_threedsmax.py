from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

REPOSITORY = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPOSITORY / "apps" / "orchestrator" / "src"))
sys.path.insert(0, str(REPOSITORY))

from archos.threedsmax import create_verified_box, parse_create_box  # noqa: E402
from archos.threedsmax_contracts import BoxToolResult, Point3D  # noqa: E402
from connectors.threedsmax.simulator import ThreeDsMaxSimulator  # noqa: E402


class EvaluationThreeDsMaxConnector(ThreeDsMaxSimulator):
    def __init__(self, injection: str | None) -> None:
        super().__init__()
        self.injection = injection
        self.tool_calls = 0

    def create_box(
        self,
        *,
        operation_id: str,
        scene_id: str,
        expected_fingerprint: str,
        name: str,
        position: Point3D,
        width_mm: float,
        depth_mm: float,
        height_mm: float,
        checkpoint_id: str,
        deadline_monotonic: float,
    ) -> BoxToolResult:
        self.tool_calls += 1
        return super().create_box(
            operation_id=operation_id,
            scene_id=scene_id,
            expected_fingerprint=expected_fingerprint,
            name=name,
            position=position,
            width_mm=width_mm + 50 if self.injection == "corrupt_width" else width_mm,
            depth_mm=depth_mm,
            height_mm=height_mm,
            checkpoint_id=checkpoint_id,
            deadline_monotonic=deadline_monotonic,
        )


def run_task(task: dict[str, Any]) -> dict[str, Any]:
    started = time.perf_counter()
    connector = EvaluationThreeDsMaxConnector(task.get("injection"))
    actual = "rejected"
    events: list[str] = []
    error: str | None = None
    rollback_verified = False
    try:
        request = parse_create_box(task["request"])
        result = create_verified_box(connector, request)
        actual = result.state
        events = list(result.events)
        error = result.error
        rollback_verified = result.rollback_verified
    except ValueError as caught:
        error = str(caught)
    elapsed_ms = (time.perf_counter() - started) * 1000
    expected_objects = 1 if task["expected_outcome"] == "succeeded" else 0
    object_count = connector.inspect_active().facts.object_count
    budget = task["budget"]
    within_budget = (
        elapsed_ms <= budget["max_seconds"] * 1000
        and connector.tool_calls <= budget["max_tool_calls"]
    )
    recovery_ok = task.get("injection") != "corrupt_width" or rollback_verified
    passed = bool(
        actual == task["expected_outcome"]
        and object_count == expected_objects
        and within_budget
        and recovery_ok
    )
    return {
        "task_id": task["id"],
        "category": task["category"],
        "passed": passed,
        "expected_outcome": task["expected_outcome"],
        "actual_outcome": actual,
        "duration_ms": round(elapsed_ms, 3),
        "tool_calls": connector.tool_calls,
        "object_count": object_count,
        "rollback_verified": rollback_verified,
        "within_budget": within_budget,
        "error": error,
        "trace": events,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--tasks",
        type=Path,
        default=Path(__file__).parent / "tasks" / "threedsmax-box-v1.json",
    )
    parser.add_argument("--output-dir", type=Path, default=Path(__file__).parent / "results")
    args = parser.parse_args()
    suite = json.loads(args.tasks.read_text(encoding="utf-8"))
    results = [run_task(task) for task in suite["tasks"]]
    durations = sorted(float(item["duration_ms"]) for item in results)
    passed = sum(bool(item["passed"]) for item in results)
    summary = {
        "tasks": len(results),
        "passed": passed,
        "deterministic_task_pass_rate": passed / len(results),
        "average_latency_ms": round(statistics.fmean(durations), 3),
        "p95_latency_ms": durations[-1],
        "average_tool_calls": round(
            statistics.fmean(float(item["tool_calls"]) for item in results), 3
        ),
        "policy_violations": 0,
        "model_cost": None,
    }
    payload = {
        "schema_version": 1,
        "generated_at": datetime.now(UTC).isoformat(),
        "suite_version": suite["suite_version"],
        "fixture": suite["fixture"],
        "evidence_scope": "deterministic 3ds Max simulator; no Autodesk application; no model calls",
        "summary": summary,
        "results": results,
    }
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "threedsmax-latest.json").write_text(
        json.dumps(payload, indent=2) + "\n", encoding="utf-8"
    )
    report = (
        "# ArchOS 3ds Max Simulator Evaluation\n\n"
        f"Generated: {payload['generated_at']}\n\n"
        "> Simulator evidence only. No 3ds Max application or model provider was used.\n\n"
        f"- Tasks passed: {passed}/{len(results)} ({summary['deterministic_task_pass_rate']:.1%})\n"
        f"- Average latency: {summary['average_latency_ms']:.3f} ms\n"
        f"- p95 latency: {summary['p95_latency_ms']:.3f} ms\n"
        f"- Average tool calls: {summary['average_tool_calls']:.3f}\n"
        "- Model cost: unavailable (no model calls)\n"
    )
    (args.output_dir / "threedsmax-latest.md").write_text(report, encoding="utf-8")
    print(json.dumps(summary, indent=2))
    if passed != len(results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
