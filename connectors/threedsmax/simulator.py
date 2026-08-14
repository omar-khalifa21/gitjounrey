from __future__ import annotations

import time
from dataclasses import replace
from hashlib import sha256

from archos.models import ConnectorMode
from archos.threedsmax_contracts import (
    BoxEntity,
    BoxToolResult,
    Point3D,
    SceneFacts,
    SceneSnapshot,
)


class ThreeDsMaxConflictError(RuntimeError):
    pass


class ThreeDsMaxSimulator:
    """Deterministic 3ds Max contract simulator; it does not use Autodesk software."""

    mode = ConnectorMode.SIMULATED

    def __init__(self) -> None:
        self._facts = SceneFacts(
            scene_id="fixture-scene-001",
            name="synthetic-empty-interior.max",
            units="millimeters",
            coordinate_system="world",
            fingerprint="sha256:empty-max-scene",
            object_count=0,
        )
        self._boxes: list[BoxEntity] = []
        self._checkpoints: dict[str, SceneSnapshot] = {}
        self._completed: dict[str, BoxToolResult] = {}

    def inspect_active(self) -> SceneSnapshot:
        return SceneSnapshot(self._facts, tuple(self._boxes))

    def create_checkpoint(self, operation_id: str) -> str:
        checkpoint_id = f"max-undo:{operation_id}"
        self._checkpoints[checkpoint_id] = self.inspect_active()
        return checkpoint_id

    def rollback(self, checkpoint_id: str) -> SceneSnapshot:
        snapshot = self._checkpoints.get(checkpoint_id)
        if snapshot is None:
            raise ThreeDsMaxConflictError("checkpoint is unknown")
        self._facts = snapshot.facts
        self._boxes = list(snapshot.boxes)
        return self.inspect_active()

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
        if operation_id in self._completed:
            return self._completed[operation_id]
        if scene_id != self._facts.scene_id:
            raise ThreeDsMaxConflictError("active scene changed")
        if expected_fingerprint != self._facts.fingerprint:
            raise ThreeDsMaxConflictError("scene fingerprint changed")
        if checkpoint_id not in self._checkpoints:
            raise ThreeDsMaxConflictError("write requires a valid checkpoint")
        if time.monotonic() >= deadline_monotonic:
            raise TimeoutError("tool deadline elapsed before the write")
        if min(width_mm, depth_mm, height_mm) <= 0:
            raise ValueError("box dimensions must be positive")
        object_id = f"sim-box-{len(self._boxes) + 1}"
        box = BoxEntity(
            object_id,
            name,
            position,
            width_mm,
            depth_mm,
            height_mm,
            operation_id,
        )
        self._boxes.append(box)
        fingerprint = "sha256:" + sha256(f"{self._facts.fingerprint}|{box}".encode()).hexdigest()
        self._facts = replace(
            self._facts, fingerprint=fingerprint, object_count=len(self._boxes)
        )
        result = BoxToolResult(operation_id, (object_id,), fingerprint, self.mode)
        self._completed[operation_id] = result
        return result
