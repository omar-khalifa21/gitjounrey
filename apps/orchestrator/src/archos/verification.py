from __future__ import annotations

from .connector import DocumentSnapshot
from .models import (
    RoomBoundaryRequest,
    ToolResult,
    VerificationAssertion,
    VerificationReport,
)


def verify_room_boundary(
    *,
    request: RoomBoundaryRequest,
    before: DocumentSnapshot,
    after: DocumentSnapshot,
    tool_result: ToolResult,
    tolerance: float = 0.001,
) -> VerificationReport:
    correlated = [
        entity for entity in after.entities if entity.operation_id == tool_result.operation_id
    ]
    expected_vertices = (
        request.origin,
        type(request.origin)(request.origin.x + request.width_mm, request.origin.y),
        type(request.origin)(
            request.origin.x + request.width_mm, request.origin.y + request.depth_mm
        ),
        type(request.origin)(request.origin.x, request.origin.y + request.depth_mm),
    )
    entity = correlated[0] if len(correlated) == 1 else None
    coordinate_match = bool(
        entity
        and len(entity.vertices) == len(expected_vertices)
        and all(
            abs(actual.x - expected.x) <= tolerance
            and abs(actual.y - expected.y) <= tolerance
            for actual, expected in zip(entity.vertices, expected_vertices, strict=True)
        )
    )
    assertions = (
        VerificationAssertion(
            "document_identity",
            after.facts.document_id == before.facts.document_id == request.expected_document_id,
            f"expected {request.expected_document_id}; observed {after.facts.document_id}",
        ),
        VerificationAssertion(
            "units",
            after.facts.units == "millimeters",
            f"observed {after.facts.units}",
        ),
        VerificationAssertion(
            "single_correlated_entity",
            len(correlated) == 1,
            f"observed {len(correlated)} entities for operation {tool_result.operation_id}",
        ),
        VerificationAssertion(
            "layer",
            bool(entity and entity.layer == request.layer),
            f"expected {request.layer}; observed {entity.layer if entity else 'none'}",
        ),
        VerificationAssertion(
            "closed_four_vertex_polyline",
            bool(entity and entity.closed and len(entity.vertices) == 4),
            "entity must be closed and contain exactly four vertices",
        ),
        VerificationAssertion(
            "coordinates",
            coordinate_match,
            f"coordinates must match within {tolerance} millimeters",
        ),
        VerificationAssertion(
            "entity_count_delta",
            after.facts.entity_count == before.facts.entity_count + 1,
            f"before={before.facts.entity_count}; after={after.facts.entity_count}",
        ),
        VerificationAssertion(
            "reported_changes",
            bool(entity and tuple(tool_result.changed_entity_ids) == (entity.entity_id,)),
            "connector changed-entity report must match the independently observed entity",
        ),
    )
    return VerificationReport(
        passed=all(assertion.passed for assertion in assertions), assertions=assertions
    )
