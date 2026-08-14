from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from .models import ConnectorMode


@dataclass(frozen=True)
class Point3D:
    x: float
    y: float
    z: float


@dataclass(frozen=True)
class SceneFacts:
    scene_id: str
    name: str
    units: str
    coordinate_system: str
    fingerprint: str
    object_count: int


@dataclass(frozen=True)
class BoxEntity:
    object_id: str
    name: str
    position: Point3D
    width_mm: float
    depth_mm: float
    height_mm: float
    operation_id: str


@dataclass(frozen=True)
class SceneSnapshot:
    facts: SceneFacts
    boxes: tuple[BoxEntity, ...]


@dataclass(frozen=True)
class BoxToolResult:
    operation_id: str
    changed_object_ids: tuple[str, ...]
    post_fingerprint: str
    connector_mode: ConnectorMode


class ThreeDsMaxConnector(Protocol):
    mode: ConnectorMode

    def inspect_active(self) -> SceneSnapshot: ...

    def create_checkpoint(self, operation_id: str) -> str: ...

    def rollback(self, checkpoint_id: str) -> SceneSnapshot: ...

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
    ) -> BoxToolResult: ...
