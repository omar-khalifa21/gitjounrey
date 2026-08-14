from __future__ import annotations

import json
import unittest
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]


class EvaluationEvidenceTests(unittest.TestCase):
    def test_task_contracts_are_complete_and_diverse(self) -> None:
        suite: dict[str, Any] = json.loads(
            (ROOT / "packages/evals/tasks/autocad-room-boundary-v1.json").read_text(
                encoding="utf-8"
            )
        )
        tasks = suite["tasks"]
        self.assertGreaterEqual(len(tasks), 10)
        self.assertTrue(
            {"easy", "boundary", "ambiguous", "adversarial", "invalid", "recovery"}
            <= {task["category"] for task in tasks}
        )
        required = {
            "id",
            "category",
            "objective",
            "allowed_assumptions",
            "request",
            "expected_outcome",
            "expected_constraints",
            "forbidden_changes",
            "budget",
        }
        for task in tasks:
            self.assertTrue(required <= set(task), task["id"])
            self.assertGreater(task["budget"]["max_seconds"], 0)
            self.assertGreaterEqual(task["budget"]["max_tool_calls"], 0)

    def test_committed_results_match_suite_and_contain_raw_traces(self) -> None:
        suite = json.loads(
            (ROOT / "packages/evals/tasks/autocad-room-boundary-v1.json").read_text(
                encoding="utf-8"
            )
        )
        evidence = json.loads(
            (ROOT / "packages/evals/results/latest.json").read_text(encoding="utf-8")
        )
        expected_ids = {task["id"] for task in suite["tasks"]}
        self.assertEqual(evidence["evidence_scope"], "deterministic simulator; no Autodesk application; no model calls")
        self.assertEqual(len(evidence["configurations"]), 2)
        for configuration in evidence["configurations"]:
            results = configuration["results"]
            self.assertEqual({result["task_id"] for result in results}, expected_ids)
            self.assertTrue(all(result["passed"] for result in results))
            self.assertEqual(configuration["summary"]["tasks"], len(expected_ids))
            for result in results:
                self.assertIn("trace", result)
                self.assertIsInstance(result["trace"], list)


if __name__ == "__main__":
    unittest.main()
