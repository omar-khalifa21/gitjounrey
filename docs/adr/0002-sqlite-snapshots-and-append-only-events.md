# ADR-0002: SQLite snapshots with append-only run events

- Status: Accepted
- Date: 2026-08-13

## Context

ArchOS must reconstruct a run after an orchestrator restart without guessing whether a connector write occurred. It also needs local development without an external database service.

## Decision

Persist each current run as a transactional JSON snapshot in SQLite and persist its sequenced events in an append-only table in the same transaction. A deterministic operation id is derived from run id, plan version, and action index. Restart recovery inspects connector state for that operation id; it verifies an observed single result but never repeats an uncertain write automatically.

Use expiring SQLite document leases to prevent concurrent local runs from mutating the same open document. Connectors receive a monotonic deadline and must reject elapsed work before mutation.

## Alternatives considered

- **Events only:** maximizes event-sourcing purity but adds reconstruction and schema-migration complexity before the first useful slice.
- **Snapshots only:** simpler, but loses the immutable sequence needed for audits and diagnosis.
- **Automatic retry after every crash:** can silently duplicate writes when the response was lost after mutation.
- **External queue/database:** useful at larger scale, but unnecessary for the current single-workstation boundary.

## Consequences

- Snapshot migrations will be required when durable schemas change.
- SQLite is appropriate for one workstation; distributed deployment would require a different lease authority.
- Recovery can terminate in `manual_review` when connector evidence is missing or ambiguous.
