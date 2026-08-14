from __future__ import annotations

import time
import unittest
from dataclasses import replace

from archos.approval import ApprovalAuthority, ApprovalError
from archos.models import Point2D, RunState, ToolResult
from archos.service import RunService
from archos.validation import parse_room_request
from connectors.autocad.simulator import AutoCadSimulator

from test_phase1 import valid_payload


class CorruptingSimulator(AutoCadSimulator):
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
        wrong_vertices = (
            vertices[0],
            Point2D(vertices[1].x + 500, vertices[1].y),
            vertices[2],
            vertices[3],
        )
        return super().create_closed_polyline(
            operation_id=operation_id,
            document_id=document_id,
            expected_fingerprint=expected_fingerprint,
            layer=layer,
            vertices=wrong_vertices,
            checkpoint_id=checkpoint_id,
            deadline_monotonic=deadline_monotonic,
        )


class ApprovalAndRollbackTests(unittest.TestCase):
    def setUp(self) -> None:
        self.authority = ApprovalAuthority(b"a" * 32, ttl_seconds=300)

    def test_approval_allows_only_exact_current_plan(self) -> None:
        connector = AutoCadSimulator()
        service = RunService(connector, approval_authority=self.authority)
        payload = valid_payload()
        payload["layer"] = "0"
        run = service.start_room_boundary(parse_room_request(payload))
        self.assertEqual(run.state, RunState.AWAITING_APPROVAL)
        issued = service.issue_approval(run.run_id)
        approved = service.approve(run.run_id, str(issued["token"]))
        self.assertEqual(approved.state, RunState.SUCCEEDED)
        self.assertIn("approval.accepted", [event.kind for event in approved.events])

    def test_changed_plan_rejects_previously_issued_approval(self) -> None:
        connector = AutoCadSimulator()
        service = RunService(connector, approval_authority=self.authority)
        payload = valid_payload()
        payload["layer"] = "0"
        run = service.start_room_boundary(parse_room_request(payload))
        issued = service.issue_approval(run.run_id)
        assert run.plan is not None
        run.plan = replace(run.plan, version=run.plan.version + 1)
        with self.assertRaisesRegex(ApprovalError, "current plan"):
            service.approve(run.run_id, str(issued["token"]))
        self.assertEqual(connector.inspect_active().facts.entity_count, 0)
        self.assertEqual(run.state, RunState.AWAITING_APPROVAL)

    def test_tampered_and_expired_tokens_are_rejected(self) -> None:
        connector = AutoCadSimulator()
        service = RunService(connector, approval_authority=self.authority)
        payload = valid_payload()
        payload["layer"] = "0"
        run = service.start_room_boundary(parse_room_request(payload))
        assert run.plan is not None
        token = self.authority.issue(run.run_id, run.plan, now=100)
        with self.assertRaisesRegex(ApprovalError, "expired"):
            self.authority.verify(token, run.run_id, run.plan, now=1000)
        token_payload, signature = token.split(".", 1)
        tampered_signature = ("A" if signature[0] != "A" else "B") + signature[1:]
        with self.assertRaisesRegex(ApprovalError, "signature"):
            self.authority.verify(f"{token_payload}.{tampered_signature}", run.run_id, run.plan)

    def test_failed_verification_rolls_back_to_checkpoint(self) -> None:
        connector = CorruptingSimulator()
        service = RunService(connector, approval_authority=self.authority)
        run = service.start_room_boundary(parse_room_request(valid_payload()))
        self.assertEqual(run.state, RunState.FAILED)
        self.assertEqual(connector.inspect_active().facts.entity_count, 0)
        self.assertIn("rollback.completed", [event.kind for event in run.events])
        self.assertIn("rollback verified", run.error or "")

    def test_unknown_checkpoint_cannot_be_rolled_back(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "unknown"):
            AutoCadSimulator().rollback(f"missing-{time.monotonic()}")


if __name__ == "__main__":
    unittest.main()
