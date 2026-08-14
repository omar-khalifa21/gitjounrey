from __future__ import annotations

import json
import os
import secrets
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from .models import to_dict
from .approval import ApprovalAuthority, ApprovalError
from .service import RunService
from .storage import SQLiteRunStore
from .validation import ValidationError, parse_room_request


def _repository_path() -> Path:
    return Path(__file__).resolve().parents[4]


sys.path.insert(0, str(_repository_path()))
from connectors.autocad.simulator import AutoCadSimulator  # noqa: E402


def _approval_key() -> bytes:
    configured = os.environ.get("ARCHOS_APPROVAL_KEY")
    if configured:
        return configured.encode()
    return secrets.token_bytes(32)


def _allowed_origins() -> set[str]:
    configured = os.environ.get("ARCHOS_ALLOWED_ORIGINS", "http://127.0.0.1:8080")
    return {origin.strip() for origin in configured.split(",") if origin.strip()}


class Handler(BaseHTTPRequestHandler):
    service = RunService(
        AutoCadSimulator(),
        SQLiteRunStore(os.environ.get("ARCHOS_DB_PATH", "data/archos.db")),
        approval_authority=ApprovalAuthority(_approval_key()),
    )

    def _json(self, status: int, payload: Any) -> None:
        body = json.dumps(payload, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        origin = self.headers.get("Origin")
        if origin in _allowed_origins():
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self, maximum_bytes: int) -> Any:
        if self.headers.get_content_type() != "application/json":
            raise ValidationError("Content-Type must be application/json")
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError as error:
            raise ValidationError("Content-Length is invalid") from error
        if length <= 0 or length > maximum_bytes:
            raise ValidationError("request body length is invalid")
        return json.loads(self.rfile.read(length))

    def _origin_permitted(self) -> bool:
        origin = self.headers.get("Origin")
        return origin is None or origin in _allowed_origins()

    def do_GET(self) -> None:  # noqa: N802
        if self.path == "/health":
            self._json(200, {"status": "ok", "connector_mode": self.service.connector.mode})
            return
        if self.path == "/metrics":
            self._json(200, self.service.metrics())
            return
        if self.path.startswith("/runs/"):
            run_id = self.path.removeprefix("/runs/")
            run = self.service.get(run_id)
            self._json(200 if run else 404, to_dict(run) if run else {"error": "run not found"})
            return
        self._json(404, {"error": "not found"})

    def do_POST(self) -> None:  # noqa: N802
        if not self._origin_permitted():
            self._json(403, {"error": "browser origin is not allowed"})
            return
        if self.path.startswith("/runs/") and self.path.endswith("/approval-token"):
            run_id = self.path.removeprefix("/runs/").removesuffix("/approval-token")
            try:
                self._json(200, self.service.issue_approval(run_id))
            except KeyError:
                self._json(404, {"error": "run not found"})
            except RuntimeError as error:
                self._json(409, {"error": str(error)})
            return
        if self.path.startswith("/runs/") and self.path.endswith("/approve"):
            run_id = self.path.removeprefix("/runs/").removesuffix("/approve")
            try:
                payload = self._read_json(20_000)
                if not isinstance(payload, dict) or set(payload) != {"token"}:
                    raise ValidationError("approval body must contain exactly token")
                token = payload["token"]
                if not isinstance(token, str):
                    raise ValidationError("approval token must be a string")
                self._json(200, to_dict(self.service.approve(run_id, token)))
            except KeyError:
                self._json(404, {"error": "run not found"})
            except (json.JSONDecodeError, ValidationError) as error:
                self._json(400, {"error": str(error)})
            except ApprovalError as error:
                self._json(403, {"error": str(error)})
            except RuntimeError as error:
                self._json(409, {"error": str(error)})
            return
        if self.path.startswith("/runs/") and self.path.endswith("/cancel"):
            run_id = self.path.removeprefix("/runs/").removesuffix("/cancel")
            try:
                self._json(200, to_dict(self.service.cancel(run_id)))
            except KeyError:
                self._json(404, {"error": "run not found"})
            except RuntimeError as error:
                self._json(409, {"error": str(error)})
            return
        if self.path != "/runs/room-boundary":
            self._json(404, {"error": "not found"})
            return
        try:
            payload = self._read_json(100_000)
            request = parse_room_request(payload)
            run = self.service.start_room_boundary(request)
            self._json(201, to_dict(run))
        except (json.JSONDecodeError, ValidationError) as error:
            self._json(400, {"error": str(error)})

    def do_OPTIONS(self) -> None:  # noqa: N802
        origin = self.headers.get("Origin")
        if origin not in _allowed_origins():
            self._json(403, {"error": "browser origin is not allowed"})
            return
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", origin)
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Max-Age", "600")
        self.send_header("Vary", "Origin")
        self.end_headers()

    def log_message(self, format: str, *args: object) -> None:
        sys.stderr.write(f"archos-api: {format % args}\n")


def main() -> None:
    recovered = Handler.service.recover_incomplete_runs()
    server = ThreadingHTTPServer(("127.0.0.1", 8765), Handler)
    print(
        "ArchOS local API listening on http://127.0.0.1:8765 "
        f"(connector: simulated; recovered runs: {len(recovered)})"
    )
    server.serve_forever()


if __name__ == "__main__":
    main()
