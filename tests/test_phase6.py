from __future__ import annotations

import json
import sqlite3
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from archos.api import Handler
from archos.service import RunService
from archos.storage import SQLiteRunStore
from archos.validation import parse_room_request
from connectors.autocad.simulator import AutoCadSimulator

from test_phase1 import valid_payload


class HardeningTests(unittest.TestCase):
    def test_event_timestamp_schema_migrates_additively(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "old.db"
            connection = sqlite3.connect(path)
            connection.executescript(
                """
                CREATE TABLE runs (
                    run_id TEXT PRIMARY KEY,
                    state TEXT NOT NULL,
                    document_id TEXT NOT NULL,
                    snapshot_json TEXT NOT NULL,
                    updated_at REAL NOT NULL
                );
                CREATE TABLE run_events (
                    run_id TEXT NOT NULL REFERENCES runs(run_id),
                    sequence INTEGER NOT NULL,
                    state TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    PRIMARY KEY (run_id, sequence)
                );
                """
            )
            connection.close()
            store = SQLiteRunStore(path)
            store.close()
            migrated = sqlite3.connect(path)
            columns = {
                row[1] for row in migrated.execute("PRAGMA table_info(run_events)").fetchall()
            }
            migrated.close()
            self.assertIn("occurred_at", columns)

    def test_metrics_are_derived_from_timestamped_events(self) -> None:
        service = RunService(AutoCadSimulator())
        run = service.start_room_boundary(parse_room_request(valid_payload()))
        metrics = service.metrics()
        state_counts = metrics["run_counts_by_state"]
        self.assertIsInstance(state_counts, dict)
        assert isinstance(state_counts, dict)
        self.assertEqual(state_counts[run.state.value], 1)
        self.assertEqual(metrics["tool_calls"], 1)
        self.assertTrue(metrics["connector_available"])
        self.assertEqual(metrics["connector_mode"], "simulated")
        self.assertIsNone(metrics["tokens"])
        self.assertTrue(all(event.occurred_at > 0 for event in run.events))

    def test_disallowed_browser_origin_cannot_mutate_local_api(self) -> None:
        original_service = Handler.service
        connector = AutoCadSimulator()
        Handler.service = RunService(connector)
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        url = f"http://127.0.0.1:{server.server_address[1]}/runs/room-boundary"
        body = json.dumps(valid_payload()).encode()
        try:
            blocked = Request(
                url,
                data=body,
                method="POST",
                headers={"Content-Type": "application/json", "Origin": "https://evil.example"},
            )
            with self.assertRaises(HTTPError) as context:
                urlopen(blocked)
            self.assertEqual(context.exception.code, 403)
            self.assertEqual(connector.inspect_active().facts.entity_count, 0)

            allowed = Request(
                url,
                data=body,
                method="POST",
                headers={
                    "Content-Type": "application/json",
                    "Origin": "http://127.0.0.1:8080",
                },
            )
            with urlopen(allowed) as response:
                result = json.load(response)
                self.assertEqual(
                    response.headers["Access-Control-Allow-Origin"],
                    "http://127.0.0.1:8080",
                )
            self.assertEqual(result["state"], "succeeded")
            self.assertEqual(connector.inspect_active().facts.entity_count, 1)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)
            Handler.service = original_service

    def test_json_content_type_is_required(self) -> None:
        original_service = Handler.service
        Handler.service = RunService(AutoCadSimulator())
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            request = Request(
                f"http://127.0.0.1:{server.server_address[1]}/runs/room-boundary",
                data=json.dumps(valid_payload()).encode(),
                method="POST",
                headers={"Content-Type": "text/plain"},
            )
            with self.assertRaises(HTTPError) as context:
                urlopen(request)
            self.assertEqual(context.exception.code, 400)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)
            Handler.service = original_service


if __name__ == "__main__":
    unittest.main()
