from __future__ import annotations

from .models import DocumentFacts, Plan, PlanAction, RoomBoundaryRequest
from .policy import classify_room_boundary


def create_room_plan(request: RoomBoundaryRequest, facts: DocumentFacts) -> Plan:
    policy = classify_room_boundary(request, facts)
    x = request.origin.x
    y = request.origin.y
    vertices = [
        {"x": x, "y": y},
        {"x": x + request.width_mm, "y": y},
        {"x": x + request.width_mm, "y": y + request.depth_mm},
        {"x": x, "y": y + request.depth_mm},
    ]
    return Plan(
        version=1,
        objective=request.objective,
        observed_facts=facts,
        assumptions=("dimensions and origin are expressed in millimeters",),
        actions=(
            PlanAction(
                tool="geometry.create_closed_polyline.v1",
                arguments={"layer": request.layer, "vertices": vertices},
                risk=policy.risk,
                requires_approval=policy.requires_approval,
            ),
        ),
        postconditions=(
            "active document identity remains unchanged",
            "exactly one correlated closed four-vertex polyline exists",
            "polyline coordinates and layer match the request",
            "no unrelated entities changed",
        ),
        checkpoint_strategy="create an AutoCAD undo mark immediately before execution",
    )
