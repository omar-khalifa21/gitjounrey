# ADR-0001: Separate orchestration from Autodesk adapters

- Status: Accepted
- Date: 2026-08-13

## Context

AutoCAD and 3ds Max expose different host APIs and lifecycle constraints. ArchOS also requires durable run state, policy enforcement, and evaluation to remain testable without embedding that logic in either application.

## Decision

Keep the TypeScript UI, Python orchestrator, and each Autodesk connector as separable processes. Exchange versioned JSON envelopes. The orchestrator owns planning, policy, persistence, approval, retries, and terminal-state decisions; connectors own host-thread execution and factual document inspection.

A deterministic simulator may implement the connector contract for automated tests, but its results must carry `connector_mode: simulated` and cannot satisfy real-host acceptance criteria.

## Alternatives considered

- **Put orchestration inside AutoCAD:** simpler first invocation, but couples durability and policy to host lifecycle and makes 3ds Max reuse poor.
- **Expose arbitrary script execution:** flexible, but violates the explicit-tool boundary and makes risk classification and schema validation unreliable.
- **Use one connector for both hosts:** hides incompatible application lifecycles and encourages host APIs to leak into shared code.

## Consequences

- Protocol compatibility and connector availability must be handled explicitly.
- Core behavior can be tested deterministically without Autodesk software.
- Real-host verification remains a separate, mandatory evidence tier.
