from __future__ import annotations

from dataclasses import replace
from hashlib import sha256
import time

from archos.connector import DocumentSnapshot, PolylineEntity
from archos.models import ConnectorMode, DocumentFacts, Point2D, ToolResult


class ConnectorConflictError(RuntimeError):
    pass


class AutoCadSimulator:
    """Deterministic local contract simulator. It is not an Autodesk integration."""

    mode = ConnectorMode.SIMULATED

    def __init__(self) -> None:
        self._entities: list[PolylineEntity] = []
        self._completed: dict[str, ToolResult] = {}
        self._checkpoints: dict[str, DocumentSnapshot] = {}
        self._facts = DocumentFacts(
            document_id="fixture-room-001",
            name="synthetic-empty-room.dwg",
            units="millimeters",
            coordinate_system="WCS",
            fingerprint="sha256:empty",
            layers=("0",),
            entity_count=0,
        )

    def inspect_active(self) -> DocumentSnapshot:
        return DocumentSnapshot(facts=self._facts, entities=tuple(self._entities))

    def create_checkpoint(self, operation_id: str) -> str:
        checkpoint_id = f"undo:{operation_id}"
        self._checkpoints[checkpoint_id] = self.inspect_active()
        return checkpoint_id

    def rollback(self, checkpoint_id: str) -> DocumentSnapshot:
        snapshot = self._checkpoints.get(checkpoint_id)
        if snapshot is None:
            raise ConnectorConflictError("checkpoint is unknown")
        self._facts = snapshot.facts
        self._entities = list(snapshot.entities)
        return self.inspect_active()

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
        if operation_id in self._completed:
            return self._completed[operation_id]
        if document_id != self._facts.document_id:
            raise ConnectorConflictError("active document changed")
        if expected_fingerprint != self._facts.fingerprint:
            raise ConnectorConflictError("document fingerprint changed")
        if checkpoint_id not in self._checkpoints:
            raise ConnectorConflictError("write requires a valid checkpoint")
        if time.monotonic() >= deadline_monotonic:
            raise TimeoutError("tool deadline elapsed before the write")
        if len(vertices) != 4:
            raise ValueError("room boundary requires four vertices")
        entity_id = f"sim-polyline-{len(self._entities) + 1}"
        entity = PolylineEntity(entity_id, layer, vertices, True, operation_id)
        self._entities.append(entity)
        layers = tuple(sorted(set(self._facts.layers) | {layer}))
        digest_input = f"{self._facts.fingerprint}|{entity}".encode()
        fingerprint = "sha256:" + sha256(digest_input).hexdigest()
        self._facts = replace(
            self._facts,
            fingerprint=fingerprint,
            layers=layers,
            entity_count=len(self._entities),
        )
        result = ToolResult(
            operation_id=operation_id,
            changed_entity_ids=(entity_id,),
            post_fingerprint=fingerprint,
            connector_mode=self.mode,
        )
        self._completed[operation_id] = result
        return result
