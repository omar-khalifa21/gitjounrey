from __future__ import annotations

import time
import unittest
import json
from pathlib import Path

from archos.threedsmax import create_verified_box, parse_create_box
from archos.threedsmax_contracts import BoxToolResult, Point3D
from connectors.threedsmax.simulator import ThreeDsMaxSimulator


def valid_box_payload() -> dict[str, object]:
    return {
        "objective": "Create a cabinet massing box",
        "scene_id": "fixture-scene-001",
        "expected_fingerprint": "sha256:empty-max-scene",
        "name": "Cabinet_Massing_01",
        "position": {"x": 100.0, "y": 200.0, "z": 0.0},
        "width_mm": 1200.0,
        "depth_mm": 600.0,
        "height_mm": 2400.0,
    }


class CorruptingThreeDsMaxSimulator(ThreeDsMaxSimulator):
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
        return super().create_box(
            operation_id=operation_id,
            scene_id=scene_id,
            expected_fingerprint=expected_fingerprint,
            name=name,
            position=position,
            width_mm=width_mm + 50,
            depth_mm=depth_mm,
            height_mm=height_mm,
            checkpoint_id=checkpoint_id,
            deadline_monotonic=deadline_monotonic,
        )


class ThreeDsMaxSliceTests(unittest.TestCase):
    def test_box_slice_executes_and_verifies_independent_scene_state(self) -> None:
        connector = ThreeDsMaxSimulator()
        result = create_verified_box(connector, parse_create_box(valid_box_payload()))
        self.assertEqual(result.state, "succeeded")
        self.assertTrue(result.verification_passed)
        self.assertEqual(result.connector_mode, "simulated")
        self.assertEqual(connector.inspect_active().facts.object_count, 1)

    def test_wrong_scene_fails_without_mutation(self) -> None:
        connector = ThreeDsMaxSimulator()
        payload = valid_box_payload()
        payload["scene_id"] = "another-scene"
        result = create_verified_box(connector, parse_create_box(payload))
        self.assertEqual(result.state, "failed")
        self.assertEqual(connector.inspect_active().facts.object_count, 0)

    def test_invalid_dimension_and_unknown_fields_are_rejected(self) -> None:
        payload = valid_box_payload()
        payload["height_mm"] = 0
        with self.assertRaisesRegex(ValueError, "height_mm"):
            parse_create_box(payload)
        payload = valid_box_payload()
        payload["script"] = "delete objects"
        with self.assertRaisesRegex(ValueError, "fields are invalid"):
            parse_create_box(payload)

    def test_failed_box_verification_restores_scene_checkpoint(self) -> None:
        connector = CorruptingThreeDsMaxSimulator()
        result = create_verified_box(connector, parse_create_box(valid_box_payload()))
        self.assertEqual(result.state, "failed")
        self.assertTrue(result.rollback_verified)
        self.assertEqual(connector.inspect_active().facts.object_count, 0)

    def test_box_operation_id_is_idempotent(self) -> None:
        connector = ThreeDsMaxSimulator()
        checkpoint = connector.create_checkpoint("box-op-1")
        deadline = time.monotonic() + 10
        first = connector.create_box(
            operation_id="box-op-1",
            scene_id="fixture-scene-001",
            expected_fingerprint="sha256:empty-max-scene",
            name="Box01",
            position=Point3D(0, 0, 0),
            width_mm=1.0,
            depth_mm=1.0,
            height_mm=1.0,
            checkpoint_id=checkpoint,
            deadline_monotonic=deadline,
        )
        second = connector.create_box(
            operation_id="box-op-1",
            scene_id="fixture-scene-001",
            expected_fingerprint="sha256:empty-max-scene",
            name="Box01",
            position=Point3D(0, 0, 0),
            width_mm=1.0,
            depth_mm=1.0,
            height_mm=1.0,
            checkpoint_id=checkpoint,
            deadline_monotonic=deadline,
        )
        self.assertEqual(first, second)
        self.assertEqual(connector.inspect_active().facts.object_count, 1)

    def test_committed_max_evidence_covers_every_task(self) -> None:
        root = Path(__file__).resolve().parents[1]
        suite = json.loads(
            (root / "packages/evals/tasks/threedsmax-box-v1.json").read_text(encoding="utf-8")
        )
        evidence = json.loads(
            (root / "packages/evals/results/threedsmax-latest.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(
            {task["id"] for task in suite["tasks"]},
            {result["task_id"] for result in evidence["results"]},
        )
        self.assertTrue(all(result["passed"] for result in evidence["results"]))
        self.assertIn("no Autodesk application", evidence["evidence_scope"])


if __name__ == "__main__":
    unittest.main()
