# ADR-0003: Exact-plan approval capabilities

- Status: Accepted
- Date: 2026-08-13

## Context

Approval must not authorize a changed plan, a different run, or an indefinitely delayed action. Planner output cannot be trusted to self-classify risk or self-authorize execution.

## Decision

The policy engine derives risk from requested operations and observed document facts. When approval is required, the orchestrator issues a short-lived HMAC capability containing the run id, plan version, and canonical SHA-256 plan hash. Execution verifies the signature, expiry, run id, version, and current hash with constant-time signature comparison.

The signing key comes from `ARCHOS_APPROVAL_KEY` and must contain at least 32 bytes. Local demo mode generates an ephemeral key when the variable is absent, deliberately invalidating outstanding approvals on restart. Tokens and signing keys are never persisted in run events.

## Alternatives considered

- **Approve by run id only:** a replanned run could reuse stale consent.
- **Trust an `approved` flag from the UI:** callers could bypass it and it would not bind to content.
- **Persist approval tokens:** increases credential exposure without improving auditability.
- **Non-expiring signatures:** leaves captured approvals usable long after document context changes.

## Consequences

- A stable signing key is required for approvals to survive a service restart.
- Approval issuance is itself an intentional local API action and should sit behind authenticated user identity before any remote/multi-user deployment.
- Plan canonicalization is part of the durable approval contract and must be versioned carefully.
