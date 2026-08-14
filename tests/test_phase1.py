from __future__ import annotations

import unittest
from dataclasses import replace
import time

from archos.models import Point2D, RiskLevel, RunState, ToolResult
from archos.policy import classify_room_boundary
from archos.service import RunService
from archos.validation import ValidationError, parse_room_request
from archos.verification import verify_room_boundary
from connectors.autocad.simulator import AutoCadSimulator


def valid_payload() -> dict[str, object]:
    return {
        "objective": "Create a 4 m by 3 m room boundary",
        "width_mm": 4000,
        "depth_mm": 3000,
        "origin": {"x": 100, "y": 200},
        "layer": "A-WALL-NEW",
        "expected_document_id": "fixture-room-001",
        "expected_fingerprint": "sha256:empty",
    }


class ValidationTests(unittest.TestCase):
    def test_rejects_unknown_field(self) -> None:
        payload = valid_payload()
        payload["surprise"] = True
        with self.assertRaisesRegex(ValidationError, "unknown=\\['surprise'\\]"):
            parse_room_request(payload)

    def test_rejects_invalid_dimension_and_layer(self) -> None:
        payload = valid_payload()
        payload["width_mm"] = 0
        with self.assertRaisesRegex(ValidationError, "width_mm"):
            parse_room_request(payload)
        payload = valid_payload()
        payload["layer"] = "bad/layer"
        with self.assertRaisesRegex(ValidationError, "does not permit"):
            parse_room_request(payload)


class PolicyTests(unittest.TestCase):
    def test_policy_escalates_stale_fingerprint(self) -> None:
        connector = AutoCadSimulator()
        facts = connector.inspect_active().facts
        request = replace(parse_room_request(valid_payload()), expected_fingerprint="stale")
        decision = classify_room_boundary(request, facts)
        self.assertEqual(decision.risk, RiskLevel.DESTRUCTIVE_WRITE)
        self.assertTrue(decision.requires_approval)


class VerticalSliceTests(unittest.TestCase):
    def test_room_boundary_executes_and_is_independently_verified(self) -> None:
        service = RunService(AutoCadSimulator())
        run = service.start_room_boundary(parse_room_request(valid_payload()))
        self.assertEqual(run.state, RunState.SUCCEEDED)
        self.assertIsNotNone(run.verification)
        assert run.verification is not None
        self.assertTrue(run.verification.passed)
        self.assertEqual(run.connector_mode, "simulated")
        self.assertEqual(
            [
                event.state
                for event in run.events
                if event.kind in {"planning.started", "execution.started", "verification.started"}
            ],
            [RunState.PLANNING, RunState.EXECUTING, RunState.VERIFYING],
        )

    def test_stale_request_stops_for_approval_without_writing(self) -> None:
        connector = AutoCadSimulator()
        service = RunService(connector)
        payload = valid_payload()
        payload["expected_fingerprint"] = "sha256:stale"
        run = service.start_room_boundary(parse_room_request(payload))
        self.assertEqual(run.state, RunState.AWAITING_APPROVAL)
        self.assertEqual(connector.inspect_active().facts.entity_count, 0)

    def test_verification_detects_wrong_geometry(self) -> None:
        connector = AutoCadSimulator()
        request = parse_room_request(valid_payload())
        before = connector.inspect_active()
        checkpoint = connector.create_checkpoint("op-1")
        result = connector.create_closed_polyline(
            operation_id="op-1",
            document_id=request.expected_document_id,
            expected_fingerprint=request.expected_fingerprint,
            layer=request.layer,
            vertices=(
                request.origin,
                Point2D(999, 200),
                Point2D(999, 999),
                Point2D(100, 999),
            ),
            checkpoint_id=checkpoint,
            deadline_monotonic=time.monotonic() + 10,
        )
        report = verify_room_boundary(
            request=request,
            before=before,
            after=connector.inspect_active(),
            tool_result=result,
        )
        self.assertFalse(report.passed)
        self.assertIn("coordinates", [item.name for item in report.assertions if not item.passed])

    def test_simulator_operation_is_idempotent(self) -> None:
        connector = AutoCadSimulator()
        checkpoint = connector.create_checkpoint("op-1")
        vertices = (Point2D(0, 0), Point2D(1, 0), Point2D(1, 1), Point2D(0, 1))
        first: ToolResult = connector.create_closed_polyline(
            operation_id="op-1",
            document_id="fixture-room-001",
            expected_fingerprint="sha256:empty",
            layer="A-WALL-NEW",
            vertices=vertices,
            checkpoint_id=checkpoint,
            deadline_monotonic=time.monotonic() + 10,
        )
        second: ToolResult = connector.create_closed_polyline(
            operation_id="op-1",
            document_id="fixture-room-001",
            expected_fingerprint="sha256:empty",
            layer="A-WALL-NEW",
            vertices=vertices,
            checkpoint_id=checkpoint,
            deadline_monotonic=time.monotonic() + 10,
        )
        self.assertEqual(first, second)
        self.assertEqual(connector.inspect_active().facts.entity_count, 1)


if __name__ == "__main__":
    unittest.main()
