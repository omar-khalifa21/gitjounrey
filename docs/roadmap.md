# Roadmap

Statuses are evidence-based: `verified`, `in progress`, `blocked`, or `planned`.

1. **Phase 0 — verified:** audit, architecture, status, baseline, and exact first-slice acceptance criteria.
2. **Phase 1 — locally verified / externally blocked:** the bounded room-boundary flow passes local contract and simulator tests; real AutoCAD proof remains unavailable.
3. **Phase 2 — verified locally:** durable SQLite-backed runs/events, cancellation, connector deadlines, retry classification, evidence-based recovery, idempotency, and document leases.
4. **Phase 3 — locally verified / externally blocked:** enforced risk policy, exact-plan approvals, checkpoint protocol, stale-token tests, and verified simulator rollback pass; real AutoCAD undo proof remains unavailable.
5. **Phase 4 — verified locally:** 12 versioned simulator tasks, deterministic assertions, same-budget direct/conservative planner comparison, raw traces, and generated report.
6. **Phase 5 — locally verified / externally blocked:** typed box contract, thin orchestrator slice, shared verified executor, host-specific inspector, 7-task simulator evaluation, and real-host procedure; actual 3ds Max adapter unavailable.
7. **Phase 6 — locally verified / externally blocked:** recovery UX, setup/verification automation, timestamped metrics, browser/body hardening, threat model, security review, and demo are complete; real-user Autodesk workflow study remains unavailable.

## External continuation

The next roadmap items require a licensed AutoCAD/3ds Max environment and appropriate human participation: implement and verify real connectors, run real-host fixtures and undo tests, then perform the documented user workflow protocol. Simulator metrics must remain separate.

No phase is marked complete until all of its applicable acceptance criteria pass. External blockers remain visible even when local implementation work is exhausted.
