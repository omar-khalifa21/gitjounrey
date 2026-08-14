# Security Review

Date: 2026-08-13

## Scope reviewed

The local Python API, run store, approval capabilities, policy logic, AutoCAD and 3ds Max simulators, TypeScript UI, evaluation scripts, and repository secret hygiene were reviewed. No real Autodesk connector, model provider, remote deployment, installer binary, or production data path exists to review.

## Findings addressed

1. **Wildcard CORS on a mutating localhost API — fixed.** The API now reflects only explicitly configured allowed origins and rejects disallowed browser origins before POST handling. It remains bound to `127.0.0.1`.
2. **Unbounded approval JSON body — fixed.** All JSON readers now require `application/json`, a valid positive `Content-Length`, and an endpoint-specific maximum.
3. **Approval reuse after plan change — covered.** Capabilities bind run id, plan version, hash, and expiry; tamper/stale regression tests pass.
4. **Audit events lacked timestamps — fixed.** Events record wall-clock timestamps and SQLite performs a forward-compatible additive migration for earlier databases.
5. **No factual local metrics endpoint — fixed.** `/metrics` derives run-state counts, average phase latencies, retries, policy denials, verification failures, tool starts, connector availability/mode, and reports unavailable model fields as `null`.
6. **No repeatable secret check — fixed.** `scripts/check_secrets.py` scans tracked text for common high-confidence credential formats. It is a guard, not a substitute for a dedicated secret scanner or history review before publication.

## Open findings

- **High before remote use:** there is no user authentication or authorization. Origin filtering is not identity. Keep the API loopback-only.
- **High before real Autodesk use:** connector host-thread locking, plugin signing, sandboxing, command restrictions, and real undo semantics are unimplemented/unverified.
- **Medium:** SQLite state is plaintext and can be modified by the workstation user. Do not store sensitive drawings, prompts, or credentials in it.
- **Medium:** approval issuance represents an intentional local UI action but is not tied to an authenticated person.
- **Medium:** there is no rate limiter or resource quota beyond request size/tool budgets.
- **Low/local:** an ephemeral approval key invalidates tokens on restart unless a private stable key is configured; this is safe but can interrupt a pending review.

## Publication gate

Run `scripts/verify.ps1`, review `git status`, inspect Git history for secrets, and keep all external integrations described as simulated/blocked. A remote deployment or real Autodesk connector requires a new security review.
