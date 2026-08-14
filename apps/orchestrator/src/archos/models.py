from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import StrEnum
import time
from typing import Any


class ConnectorMode(StrEnum):
    SIMULATED = "simulated"
    REAL = "real"


class RiskLevel(StrEnum):
    READ = "read"
    REVERSIBLE_WRITE = "reversible_write"
    DESTRUCTIVE_WRITE = "destructive_write"
    EXTERNAL_SIDE_EFFECT = "external_side_effect"


class RunState(StrEnum):
    CREATED = "created"
    PLANNING = "planning"
    AWAITING_APPROVAL = "awaiting_approval"
    EXECUTING = "executing"
    VERIFYING = "verifying"
    FAILED = "failed"
    CANCELLED = "cancelled"
    SUCCEEDED = "succeeded"


@dataclass(frozen=True)
class Point2D:
    x: float
    y: float


@dataclass(frozen=True)
class RoomBoundaryRequest:
    objective: str
    width_mm: float
    depth_mm: float
    origin: Point2D
    layer: str
    expected_document_id: str
    expected_fingerprint: str


@dataclass(frozen=True)
class DocumentFacts:
    document_id: str
    name: str
    units: str
    coordinate_system: str
    fingerprint: str
    layers: tuple[str, ...]
    entity_count: int


@dataclass(frozen=True)
class PlanAction:
    tool: str
    arguments: dict[str, Any]
    risk: RiskLevel
    requires_approval: bool


@dataclass(frozen=True)
class Plan:
    version: int
    objective: str
    observed_facts: DocumentFacts
    assumptions: tuple[str, ...]
    actions: tuple[PlanAction, ...]
    postconditions: tuple[str, ...]
    checkpoint_strategy: str


@dataclass(frozen=True)
class ToolResult:
    operation_id: str
    changed_entity_ids: tuple[str, ...]
    post_fingerprint: str
    connector_mode: ConnectorMode


@dataclass(frozen=True)
class VerificationAssertion:
    name: str
    passed: bool
    detail: str


@dataclass(frozen=True)
class VerificationReport:
    passed: bool
    assertions: tuple[VerificationAssertion, ...]


@dataclass(frozen=True)
class RunEvent:
    sequence: int
    state: RunState
    kind: str
    payload: dict[str, Any] = field(default_factory=dict)
    occurred_at: float = field(default_factory=time.time)


@dataclass
class Run:
    run_id: str
    state: RunState
    connector_mode: ConnectorMode
    request: RoomBoundaryRequest
    plan: Plan | None = None
    verification: VerificationReport | None = None
    events: list[RunEvent] = field(default_factory=list)
    error: str | None = None


def to_dict(value: Any) -> Any:
    """Convert dataclass and enum graphs into JSON-compatible values."""
    if hasattr(value, "__dataclass_fields__"):
        return {key: to_dict(item) for key, item in asdict(value).items()}
    if isinstance(value, StrEnum):
        return value.value
    if isinstance(value, dict):
        return {key: to_dict(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_dict(item) for item in value]
    return value
