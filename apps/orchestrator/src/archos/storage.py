from __future__ import annotations

import json
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any

from .models import (
    ConnectorMode,
    DocumentFacts,
    Plan,
    PlanAction,
    RiskLevel,
    Run,
    RunEvent,
    RunState,
    VerificationAssertion,
    VerificationReport,
    to_dict,
)
from .validation import parse_room_request


class SQLiteRunStore:
    """Transactional run snapshots plus append-only event records."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._connection = sqlite3.connect(self.path, check_same_thread=False)
        self._connection.row_factory = sqlite3.Row
        self._lock = threading.RLock()
        with self._connection:
            self._connection.execute("PRAGMA journal_mode=WAL")
            self._connection.execute("PRAGMA foreign_keys=ON")
            self._connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS runs (
                    run_id TEXT PRIMARY KEY,
                    state TEXT NOT NULL,
                    document_id TEXT NOT NULL,
                    snapshot_json TEXT NOT NULL,
                    updated_at REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS run_events (
                    run_id TEXT NOT NULL REFERENCES runs(run_id),
                    sequence INTEGER NOT NULL,
                    state TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    occurred_at REAL NOT NULL DEFAULT 0,
                    PRIMARY KEY (run_id, sequence)
                );
                CREATE TABLE IF NOT EXISTS document_leases (
                    document_id TEXT PRIMARY KEY,
                    run_id TEXT NOT NULL,
                    expires_at REAL NOT NULL
                );
                """
            )
            event_columns = {
                row["name"]
                for row in self._connection.execute("PRAGMA table_info(run_events)").fetchall()
            }
            if "occurred_at" not in event_columns:
                self._connection.execute(
                    "ALTER TABLE run_events ADD COLUMN occurred_at REAL NOT NULL DEFAULT 0"
                )

    def close(self) -> None:
        with self._lock:
            self._connection.close()

    def save(self, run: Run) -> None:
        snapshot = json.dumps(to_dict(run), separators=(",", ":"), sort_keys=True)
        with self._lock, self._connection:
            self._connection.execute(
                """
                INSERT INTO runs(run_id, state, document_id, snapshot_json, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(run_id) DO UPDATE SET
                    state=excluded.state,
                    document_id=excluded.document_id,
                    snapshot_json=excluded.snapshot_json,
                    updated_at=excluded.updated_at
                """,
                (
                    run.run_id,
                    run.state.value,
                    run.request.expected_document_id,
                    snapshot,
                    time.time(),
                ),
            )
            self._connection.executemany(
                """
                INSERT OR IGNORE INTO run_events(
                    run_id, sequence, state, kind, payload_json, occurred_at
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        run.run_id,
                        event.sequence,
                        event.state.value,
                        event.kind,
                        json.dumps(to_dict(event.payload), separators=(",", ":"), sort_keys=True),
                        event.occurred_at,
                    )
                    for event in run.events
                ],
            )

    def get(self, run_id: str) -> Run | None:
        with self._lock:
            row = self._connection.execute(
                "SELECT snapshot_json FROM runs WHERE run_id = ?", (run_id,)
            ).fetchone()
        return _run_from_dict(json.loads(row["snapshot_json"])) if row else None

    def list_nonterminal(self) -> list[Run]:
        terminal = (RunState.FAILED.value, RunState.CANCELLED.value, RunState.SUCCEEDED.value)
        with self._lock:
            rows = self._connection.execute(
                "SELECT snapshot_json FROM runs WHERE state NOT IN (?, ?, ?) ORDER BY updated_at",
                terminal,
            ).fetchall()
        return [_run_from_dict(json.loads(row["snapshot_json"])) for row in rows]

    def list_all(self) -> list[Run]:
        with self._lock:
            rows = self._connection.execute(
                "SELECT snapshot_json FROM runs ORDER BY updated_at"
            ).fetchall()
        return [_run_from_dict(json.loads(row["snapshot_json"])) for row in rows]

    def acquire_lease(self, document_id: str, run_id: str, ttl_seconds: float = 30.0) -> bool:
        now = time.time()
        with self._lock, self._connection:
            self._connection.execute(
                "DELETE FROM document_leases WHERE document_id = ? AND expires_at <= ?",
                (document_id, now),
            )
            try:
                self._connection.execute(
                    "INSERT INTO document_leases(document_id, run_id, expires_at) VALUES (?, ?, ?)",
                    (document_id, run_id, now + ttl_seconds),
                )
                return True
            except sqlite3.IntegrityError:
                owner = self._connection.execute(
                    "SELECT run_id FROM document_leases WHERE document_id = ?", (document_id,)
                ).fetchone()
                return bool(owner and owner["run_id"] == run_id)

    def release_lease(self, document_id: str, run_id: str) -> None:
        with self._lock, self._connection:
            self._connection.execute(
                "DELETE FROM document_leases WHERE document_id = ? AND run_id = ?",
                (document_id, run_id),
            )


def _facts(value: dict[str, Any]) -> DocumentFacts:
    return DocumentFacts(
        document_id=value["document_id"],
        name=value["name"],
        units=value["units"],
        coordinate_system=value["coordinate_system"],
        fingerprint=value["fingerprint"],
        layers=tuple(value["layers"]),
        entity_count=value["entity_count"],
    )


def _run_from_dict(value: dict[str, Any]) -> Run:
    request = parse_room_request(value["request"])
    plan_value = value.get("plan")
    plan = None
    if plan_value:
        plan = Plan(
            version=plan_value["version"],
            objective=plan_value["objective"],
            observed_facts=_facts(plan_value["observed_facts"]),
            assumptions=tuple(plan_value["assumptions"]),
            actions=tuple(
                PlanAction(
                    tool=action["tool"],
                    arguments=action["arguments"],
                    risk=RiskLevel(action["risk"]),
                    requires_approval=action["requires_approval"],
                )
                for action in plan_value["actions"]
            ),
            postconditions=tuple(plan_value["postconditions"]),
            checkpoint_strategy=plan_value["checkpoint_strategy"],
        )
    verification_value = value.get("verification")
    verification = None
    if verification_value:
        verification = VerificationReport(
            passed=verification_value["passed"],
            assertions=tuple(
                VerificationAssertion(item["name"], item["passed"], item["detail"])
                for item in verification_value["assertions"]
            ),
        )
    return Run(
        run_id=value["run_id"],
        state=RunState(value["state"]),
        connector_mode=ConnectorMode(value["connector_mode"]),
        request=request,
        plan=plan,
        verification=verification,
        events=[
            RunEvent(
                sequence=event["sequence"],
                state=RunState(event["state"]),
                kind=event["kind"],
                payload=event["payload"],
                occurred_at=float(event.get("occurred_at", 0)),
            )
            for event in value["events"]
        ],
        error=value.get("error"),
    )
