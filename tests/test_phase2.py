from __future__ import annotations

import tempfile
import time
import unittest
from pathlib import Path

from archos.connector import DocumentSnapshot
from archos.models import Point2D, RunState, ToolResult
from archos.service import RunService
from archos.storage import SQLiteRunStore
from archos.validation import parse_room_request
from connectors.autocad.simulator import AutoCadSimulator

from test_phase1 import valid_payload


class DelegatingConnector:
    def __init__(self, inner: AutoCadSimulator) -> None:
        self.inner = inner
        self.mode = inner.mode

    def inspect_active(self) -> DocumentSnapshot:
        return self.inner.inspect_active()

    def create_checkpoint(self, operation_id: str) -> str:
        return self.inner.create_checkpoint(operation_id)

    def rollback(self, checkpoint_id: str) -> DocumentSnapshot:
        return self.inner.rollback(checkpoint_id)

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
        return self.inner.create_closed_polyline(
            operation_id=operation_id,
            document_id=document_id,
            expected_fingerprint=expected_fingerprint,
            layer=layer,
            vertices=vertices,
            checkpoint_id=checkpoint_id,
            deadline_monotonic=deadline_monotonic,
        )


class CrashAfterWriteConnector(DelegatingConnector):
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
        self.inner.create_closed_polyline(
            operation_id=operation_id,
            document_id=document_id,
            expected_fingerprint=expected_fingerprint,
            layer=layer,
            vertices=vertices,
            checkpoint_id=checkpoint_id,
            deadline_monotonic=deadline_monotonic,
        )
        raise SystemExit("simulated orchestrator crash after connector write")


class TimeoutOnceConnector(DelegatingConnector):
    def __init__(self, inner: AutoCadSimulator) -> None:
        super().__init__(inner)
        self.attempts = 0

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
        self.attempts += 1
        if self.attempts == 1:
            raise TimeoutError("injected transient timeout")
        return self.inner.create_closed_polyline(
            operation_id=operation_id,
            document_id=document_id,
            expected_fingerprint=expected_fingerprint,
            layer=layer,
            vertices=vertices,
            checkpoint_id=checkpoint_id,
            deadline_monotonic=deadline_monotonic,
        )


class DurableExecutionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temporary.name) / "runs.db"

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def test_restart_observes_completed_write_without_repeating_it(self) -> None:
        simulator = AutoCadSimulator()
        store = SQLiteRunStore(self.db_path)
        crashing = RunService(CrashAfterWriteConnector(simulator), store)
        with self.assertRaises(SystemExit):
            crashing.start_room_boundary(parse_room_request(valid_payload()))
        persisted = store.list_nonterminal()
        self.assertEqual(len(persisted), 1)
        self.assertEqual(persisted[0].state, RunState.EXECUTING)

        restarted = RunService(simulator, store)
        recovered = restarted.recover_incomplete_runs()
        self.assertEqual(recovered[0].state, RunState.SUCCEEDED)
        self.assertEqual(simulator.inspect_active().facts.entity_count, 1)
        self.assertIn("recovery.result_observed", [event.kind for event in recovered[0].events])
        store.close()

    def test_timeout_is_retried_once_and_audited(self) -> None:
        connector = TimeoutOnceConnector(AutoCadSimulator())
        store = SQLiteRunStore(self.db_path)
        run = RunService(connector, store).start_room_boundary(
            parse_room_request(valid_payload())
        )
        self.assertEqual(run.state, RunState.SUCCEEDED)
        self.assertEqual(connector.attempts, 2)
        self.assertIn("tool.retry_scheduled", [event.kind for event in run.events])
        store.close()

    def test_elapsed_deadline_prevents_connector_write(self) -> None:
        connector = AutoCadSimulator()
        checkpoint = connector.create_checkpoint("expired-op")
        with self.assertRaisesRegex(TimeoutError, "deadline elapsed"):
            connector.create_closed_polyline(
                operation_id="expired-op",
                document_id="fixture-room-001",
                expected_fingerprint="sha256:empty",
                layer="A-WALL-NEW",
                vertices=(Point2D(0, 0), Point2D(1, 0), Point2D(1, 1), Point2D(0, 1)),
                checkpoint_id=checkpoint,
                deadline_monotonic=time.monotonic() - 1,
            )
        self.assertEqual(connector.inspect_active().facts.entity_count, 0)

    def test_cancellation_before_execution_is_durable_and_prevents_write(self) -> None:
        simulator = AutoCadSimulator()
        store = SQLiteRunStore(self.db_path)
        payload = valid_payload()
        payload["expected_fingerprint"] = "sha256:stale"
        service = RunService(simulator, store)
        run = service.start_room_boundary(parse_room_request(payload))
        cancelled = service.cancel(run.run_id)
        self.assertEqual(cancelled.state, RunState.CANCELLED)
        self.assertEqual(store.get(run.run_id).state, RunState.CANCELLED)  # type: ignore[union-attr]
        self.assertEqual(simulator.inspect_active().facts.entity_count, 0)
        store.close()

    def test_document_lease_has_single_owner_and_can_be_released(self) -> None:
        first = SQLiteRunStore(self.db_path)
        second = SQLiteRunStore(self.db_path)
        self.assertTrue(first.acquire_lease("doc-1", "run-1"))
        self.assertFalse(second.acquire_lease("doc-1", "run-2"))
        first.release_lease("doc-1", "run-1")
        self.assertTrue(second.acquire_lease("doc-1", "run-2"))
        first.close()
        second.close()


if __name__ == "__main__":
    unittest.main()
