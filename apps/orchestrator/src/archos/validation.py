from __future__ import annotations

from typing import Any

from .models import Point2D, RoomBoundaryRequest


class ValidationError(ValueError):
    pass


def _require_exact_fields(value: dict[str, Any], expected: set[str], context: str) -> None:
    actual = set(value)
    if actual != expected:
        missing = sorted(expected - actual)
        unknown = sorted(actual - expected)
        raise ValidationError(f"{context} fields invalid; missing={missing}, unknown={unknown}")


def _positive_number(value: Any, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValidationError(f"{name} must be a number")
    result = float(value)
    if result <= 0 or result > 1_000_000:
        raise ValidationError(f"{name} must be greater than 0 and at most 1000000")
    return result


def _finite_coordinate(value: Any, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValidationError(f"{name} must be a number")
    result = float(value)
    if not (-10_000_000 <= result <= 10_000_000):
        raise ValidationError(f"{name} is outside the supported coordinate range")
    return result


def _non_empty_string(value: Any, name: str, maximum: int) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{name} must be a non-empty string")
    result = value.strip()
    if len(result) > maximum:
        raise ValidationError(f"{name} must be at most {maximum} characters")
    return result


def parse_room_request(payload: Any) -> RoomBoundaryRequest:
    if not isinstance(payload, dict):
        raise ValidationError("request body must be an object")
    _require_exact_fields(
        payload,
        {
            "objective",
            "width_mm",
            "depth_mm",
            "origin",
            "layer",
            "expected_document_id",
            "expected_fingerprint",
        },
        "request",
    )
    origin = payload["origin"]
    if not isinstance(origin, dict):
        raise ValidationError("origin must be an object")
    _require_exact_fields(origin, {"x", "y"}, "origin")
    layer = _non_empty_string(payload["layer"], "layer", 255)
    if any(character in layer for character in '<>/\\":;?*|=,`'):
        raise ValidationError("layer contains characters AutoCAD does not permit")
    return RoomBoundaryRequest(
        objective=_non_empty_string(payload["objective"], "objective", 500),
        width_mm=_positive_number(payload["width_mm"], "width_mm"),
        depth_mm=_positive_number(payload["depth_mm"], "depth_mm"),
        origin=Point2D(
            x=_finite_coordinate(origin["x"], "origin.x"),
            y=_finite_coordinate(origin["y"], "origin.y"),
        ),
        layer=layer,
        expected_document_id=_non_empty_string(
            payload["expected_document_id"], "expected_document_id", 255
        ),
        expected_fingerprint=_non_empty_string(
            payload["expected_fingerprint"], "expected_fingerprint", 255
        ),
    )
