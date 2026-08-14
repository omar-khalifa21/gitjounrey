from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any
from uuid import uuid4

from .models import ConnectorMode, RiskLevel
from .threedsmax_contracts import (
    BoxToolResult,
    Point3D,
    ThreeDsMaxConnector,
)
from .verified_executor import execute_checkpointed


@dataclass(frozen=True)
class CreateBoxRequest:
    objective: str
    scene_id: str
    expected_fingerprint: str
    name: str
    position: Point3D
    width_mm: float
    depth_mm: float
    height_mm: float


@dataclass(frozen=True)
class BoxRunResult:
    state: str
    connector_mode: ConnectorMode
    risk: RiskLevel
    verification_passed: bool
    verification_details: tuple[str, ...]
    changed_object_ids: tuple[str, ...]
    rollback_verified: bool
    error: str | None
    events: tuple[str, ...]


def parse_create_box(payload: Any) -> CreateBoxRequest:
    expected = {
        "objective",
        "scene_id",
        "expected_fingerprint",
        "name",
        "position",
        "width_mm",
        "depth_mm",
        "height_mm",
    }
    if not isinstance(payload, dict) or set(payload) != expected:
        raise ValueError("create-box request fields are invalid")
    position = payload["position"]
    if not isinstance(position, dict) or set(position) != {"x", "y", "z"}:
        raise ValueError("position fields are invalid")
    strings = ("objective", "scene_id", "expected_fingerprint", "name")
    if any(not isinstance(payload[key], str) or not payload[key].strip() for key in strings):
        raise ValueError("string fields must be non-empty")
    dimensions = []
    for key in ("width_mm", "depth_mm", "height_mm"):
        value = payload[key]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 < value <= 1_000_000:
            raise ValueError(f"{key} must be positive and at most 1000000")
        dimensions.append(float(value))
    coordinates = []
    for key in ("x", "y", "z"):
        value = position[key]
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"position.{key} must be numeric")
        coordinates.append(float(value))
    return CreateBoxRequest(
        objective=payload["objective"].strip(),
        scene_id=payload["scene_id"].strip(),
        expected_fingerprint=payload["expected_fingerprint"].strip(),
        name=payload["name"].strip(),
        position=Point3D(*coordinates),
        width_mm=dimensions[0],
        depth_mm=dimensions[1],
        height_mm=dimensions[2],
    )


def create_verified_box(
    connector: ThreeDsMaxConnector, request: CreateBoxRequest
) -> BoxRunResult:
    before = connector.inspect_active()
    events = ["scene.inspected", "plan.created"]
    if before.facts.scene_id != request.scene_id:
        return BoxRunResult(
            "failed",
            connector.mode,
            RiskLevel.REVERSIBLE_WRITE,
            False,
            ("active scene identity does not match request",),
            (),
            False,
            "active scene changed",
            tuple(events),
        )
    operation_id = f"box:{uuid4()}"

    def execute(checkpoint_id: str) -> BoxToolResult:
        events.extend(("checkpoint.created", "tool.started"))
        return connector.create_box(
            operation_id=operation_id,
            scene_id=request.scene_id,
            expected_fingerprint=request.expected_fingerprint,
            name=request.name,
            position=request.position,
            width_mm=request.width_mm,
            depth_mm=request.depth_mm,
            height_mm=request.height_mm,
            checkpoint_id=checkpoint_id,
            deadline_monotonic=time.monotonic() + 10,
        )

    def verify(result: BoxToolResult) -> tuple[bool, tuple[str, ...]]:
        events.extend(("tool.completed", "verification.started"))
        after = connector.inspect_active()
        correlated = [box for box in after.boxes if box.operation_id == result.operation_id]
        box = correlated[0] if len(correlated) == 1 else None
        checks = {
            "active scene unchanged": after.facts.scene_id == before.facts.scene_id,
            "one correlated object": len(correlated) == 1,
            "object count increased by one": after.facts.object_count == before.facts.object_count + 1,
            "name and position match": bool(
                box and box.name == request.name and box.position == request.position
            ),
            "dimensions match": bool(
                box
                and box.width_mm == request.width_mm
                and box.depth_mm == request.depth_mm
                and box.height_mm == request.height_mm
            ),
            "changed object report matches": bool(
                box and result.changed_object_ids == (box.object_id,)
            ),
        }
        return all(checks.values()), tuple(
            f"{name}: {'passed' if passed else 'failed'}" for name, passed in checks.items()
        )

    try:
        outcome = execute_checkpointed(
            connector=connector,
            operation_id=operation_id,
            execute=execute,
            verify=verify,
        )
    except Exception as error:
        return BoxRunResult(
            "failed",
            connector.mode,
            RiskLevel.REVERSIBLE_WRITE,
            False,
            (str(error),),
            (),
            False,
            str(error),
            tuple(events),
        )
    if outcome.verification_passed:
        events.append("run.succeeded")
        return BoxRunResult(
            "succeeded",
            connector.mode,
            RiskLevel.REVERSIBLE_WRITE,
            True,
            outcome.verification_details,
            outcome.result.changed_object_ids,
            False,
            None,
            tuple(events),
        )
    restored = outcome.rollback_snapshot
    rollback_verified = bool(
        restored
        and restored.facts.fingerprint == before.facts.fingerprint
        and restored.facts.object_count == before.facts.object_count
    )
    events.extend(("rollback.completed", "run.failed"))
    return BoxRunResult(
        "failed",
        connector.mode,
        RiskLevel.REVERSIBLE_WRITE,
        False,
        outcome.verification_details,
        outcome.result.changed_object_ids,
        rollback_verified,
        "verification failed",
        tuple(events),
    )
