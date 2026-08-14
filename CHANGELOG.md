# Changelog

All notable repository changes are recorded here. The project does not yet have a release.

## Unreleased

### Added

- Phase 0 repository audit and current-state architecture.
- Precise first AutoCAD vertical-slice proposal and acceptance criteria.
- Implementation status, roadmap, verification guide, ADR structure, and factual README.
- Initial Git ignore rules and license decision.
- Versioned room-boundary request contract and strict boundary validation.
- Policy-classified plan, deterministic AutoCAD connector simulator, checkpointed idempotent write, and independent verification.
- Local Python HTTP API plus a minimal TypeScript UI for plan, state, connector-mode, verification, and trace display.
- Seven Phase 1 unit and integration tests.
- Durable SQLite snapshots and append-only event records.
- Pre-execution cancellation, retry classification, connector deadlines, document leases, and restart recovery that does not repeat uncertain writes.
- Strict Python type checking and linting with pinned development tools.
- Signed, expiring approval capabilities bound to exact run and plan content.
- Approval UI flow plus audited rollback and restoration verification in the simulator.
- Twelve-task deterministic simulator evaluation suite spanning easy, boundary, ambiguous, adversarial, invalid, and recovery cases.
- Same-budget direct/conservative planner comparison with generated report and committed raw traces.
- Typed 3ds Max box/scene contracts, deterministic simulator, and shared connector-agnostic verified executor.
- Seven-task 3ds Max simulator evaluation and an explicit real-host verification procedure.
- Loopback API origin allowlist, bounded JSON bodies, timestamped audit events with additive SQLite migration, and factual metrics.
- Improved verification/error/recovery UI, one-command setup/verification, tracked-file secret scan, threat model, and security review.
