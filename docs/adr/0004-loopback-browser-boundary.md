# ADR-0004: Restrict the local browser boundary

- Status: Accepted
- Date: 2026-08-13

## Context

The UI is served from one loopback port and calls a mutating API on another. Wildcard CORS would allow an arbitrary website opened in the designer's browser to submit or approve requests against localhost.

## Decision

Bind the API only to `127.0.0.1`, allow browser origins from the explicit `ARCHOS_ALLOWED_ORIGINS` list (default `http://127.0.0.1:8080`), reject other `Origin` values before POST handling, and respond to preflight only for allowed origins. Require JSON content type and endpoint-specific body limits. Return no-store and no-sniff response headers.

Requests without an `Origin` remain available to local CLI/test clients. This boundary is not authentication and must not be used to justify remote exposure.

## Alternatives considered

- **Wildcard CORS:** convenient but exposes mutating localhost endpoints to arbitrary browser origins.
- **Disable CORS and co-host the UI:** stronger same-origin simplicity, but would require adding static-file serving/bundling to the deliberately small Python API.
- **Authentication now:** necessary before remote/multi-user use, but premature without an identity/deployment boundary; origin restriction still reduces current browser risk.

## Consequences

- Contributors serving the UI on a different origin must configure it explicitly.
- Local non-browser processes can still reach the loopback API; workstation compromise is outside CORS protection.
- Any remote deployment requires authentication, authorization, TLS, rate limiting, and a new security review.
