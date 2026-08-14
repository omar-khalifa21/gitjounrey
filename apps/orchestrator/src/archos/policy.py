from __future__ import annotations

from dataclasses import dataclass

from .models import DocumentFacts, RiskLevel, RoomBoundaryRequest


@dataclass(frozen=True)
class PolicyDecision:
    risk: RiskLevel
    requires_approval: bool
    reasons: tuple[str, ...]


def classify_room_boundary(request: RoomBoundaryRequest, facts: DocumentFacts) -> PolicyDecision:
    """Derive risk from facts; planner input cannot lower this classification."""
    reasons: list[str] = []
    risk = RiskLevel.REVERSIBLE_WRITE
    requires_approval = False
    if request.expected_document_id != facts.document_id:
        reasons.append("active document does not match the request")
        risk = RiskLevel.DESTRUCTIVE_WRITE
        requires_approval = True
    if request.expected_fingerprint != facts.fingerprint:
        reasons.append("document changed after the request was prepared")
        risk = RiskLevel.DESTRUCTIVE_WRITE
        requires_approval = True
    if facts.units != "millimeters":
        reasons.append("active document is not in millimeters")
        risk = RiskLevel.DESTRUCTIVE_WRITE
        requires_approval = True
    if request.layer in facts.layers:
        reasons.append("target layer already exists and may contain unrelated entities")
        risk = RiskLevel.DESTRUCTIVE_WRITE
        requires_approval = True
    if not reasons:
        reasons.append("new geometry is protected by an undo checkpoint")
    return PolicyDecision(risk=risk, requires_approval=requires_approval, reasons=tuple(reasons))
