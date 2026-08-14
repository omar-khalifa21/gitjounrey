from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from dataclasses import dataclass

from .models import Plan, to_dict


class ApprovalError(ValueError):
    pass


@dataclass(frozen=True)
class ApprovalClaims:
    run_id: str
    plan_version: int
    plan_hash: str
    expires_at: int


def plan_hash(plan: Plan) -> str:
    canonical = json.dumps(to_dict(plan), separators=(",", ":"), sort_keys=True).encode()
    return hashlib.sha256(canonical).hexdigest()


class ApprovalAuthority:
    def __init__(self, signing_key: bytes, ttl_seconds: int = 300) -> None:
        if len(signing_key) < 32:
            raise ValueError("approval signing key must contain at least 32 bytes")
        self._signing_key = signing_key
        self.ttl_seconds = ttl_seconds

    def issue(self, run_id: str, plan: Plan, now: int | None = None) -> str:
        issued_at = int(time.time()) if now is None else now
        claims = {
            "run_id": run_id,
            "plan_version": plan.version,
            "plan_hash": plan_hash(plan),
            "expires_at": issued_at + self.ttl_seconds,
        }
        payload = _encode(json.dumps(claims, separators=(",", ":"), sort_keys=True).encode())
        signature = _encode(hmac.digest(self._signing_key, payload.encode(), "sha256"))
        return f"{payload}.{signature}"

    def verify(
        self, token: str, run_id: str, plan: Plan, now: int | None = None
    ) -> ApprovalClaims:
        try:
            payload, encoded_signature = token.split(".", 1)
            supplied_signature = _decode(encoded_signature)
            expected_signature = hmac.digest(self._signing_key, payload.encode(), "sha256")
            if not hmac.compare_digest(supplied_signature, expected_signature):
                raise ApprovalError("approval signature is invalid")
            value = json.loads(_decode(payload))
            claims = ApprovalClaims(
                run_id=value["run_id"],
                plan_version=int(value["plan_version"]),
                plan_hash=value["plan_hash"],
                expires_at=int(value["expires_at"]),
            )
        except ApprovalError:
            raise
        except (ValueError, KeyError, TypeError, json.JSONDecodeError) as error:
            raise ApprovalError("approval token is malformed") from error
        current_time = int(time.time()) if now is None else now
        if claims.expires_at < current_time:
            raise ApprovalError("approval token has expired")
        if claims.run_id != run_id:
            raise ApprovalError("approval token belongs to another run")
        if claims.plan_version != plan.version or claims.plan_hash != plan_hash(plan):
            raise ApprovalError("approval token does not match the current plan")
        return claims


def _encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode()


def _decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
