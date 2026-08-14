from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from .models import ConnectorMode, DocumentFacts, Point2D, ToolResult


@dataclass(frozen=True)
class PolylineEntity:
    entity_id: str
    layer: str
    vertices: tuple[Point2D, ...]
    closed: bool
    operation_id: str


@dataclass(frozen=True)
class DocumentSnapshot:
    facts: DocumentFacts
    entities: tuple[PolylineEntity, ...]


class AutoCadConnector(Protocol):
    mode: ConnectorMode

    def inspect_active(self) -> DocumentSnapshot: ...

    def create_checkpoint(self, operation_id: str) -> str: ...

    def rollback(self, checkpoint_id: str) -> DocumentSnapshot: ...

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
    ) -> ToolResult: ...
