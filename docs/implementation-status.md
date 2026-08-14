# Implementation Status

Last updated: 2026-08-13

## Summary

All independently achievable work through Phase 6 is locally verified. Phase 1 and the real-host portions of Phases 3 and 5 remain blocked because Autodesk applications are unavailable. The Phase 6 real-user workflow test also remains blocked because there is no external participant or real host. No blocked criterion is claimed as complete.

| Phase | Status | Evidence | Remaining work / blocker |
|---|---|---|---|
| 0 — Repository audit | Verified | `docs/architecture/current-state.md`; Markdown link check; `git diff --check` | None |
| 1 — Real vertical slice | Locally verified / externally blocked | 7 unit/integration tests; TypeScript build; HTTP smoke test | AutoCAD unavailable for required real end-to-end proof |
| 2 — Durable execution | Verified locally | 12-test suite includes durable cancellation, deadline, retry, lease, and crash-recovery cases | Real connector recovery behavior remains externally unverified |
| 3 — Policy and rollback | Locally verified / externally blocked | 17-test suite covers exact-plan, tamper, expiry, policy escalation, and verified rollback | AutoCAD undo/checkpoint integration unavailable |
| 4 — Evaluation harness | Verified locally | Reproducible runner; 12 tasks; 2 configurations; generated raw evidence/report; evidence-integrity tests | Real AutoCAD fixture evaluation unavailable |
| 5 — 3ds Max adapter | Locally verified / externally blocked | Typed adapter contract; shared executor; 6 tests; 7/7 generated simulator tasks | Real 3ds Max SDK/runtime and host verification unavailable |
| 6 — Product hardening | Locally verified / externally blocked | Setup and full verification scripts pass; 29 tests; origin/body hardening; timestamp migration; metrics; recovery UI; threat model/security review | Real-user Autodesk workflow test unavailable |

## Implemented

- Repository discovery and toolchain audit.
- Explicit process boundaries and vertical-slice design.
- Local-versus-external acceptance criteria.
- Initial roadmap, verification guide, ADR index, changelog, and license decision.
- Versioned JSON request schema and strict runtime parsing.
- Policy-classified room plan and legal in-memory run transitions.
- Deterministic connector simulator with checkpoint enforcement and operation idempotency.
- Independent room geometry, document, unit, mutation-count, and changed-id assertions.
- Local HTTP API and TypeScript trace UI.
- Transactional SQLite run snapshots and sequenced append-only event rows.
- Bounded retry classification for timeouts/unavailability and connector-enforced monotonic deadlines.
- Durable cancellation, expiring per-document leases, and evidence-based restart recovery.
- Short-lived HMAC approval capabilities bound to run id, plan version, and canonical plan hash.
- Audited simulator rollback with restored document fingerprint/entity-count verification.
- Versioned 12-task evaluation suite with per-task budgets and deterministic constraints.
- Same-budget direct/conservative planner comparison, generated report, and committed raw traces.
- Typed 3ds Max box/scene contract, deterministic simulator, shared verified executor, host-specific assertions, and seven-task raw evaluation.
- Origin-restricted loopback API, bounded JSON readers, timestamped audit events with additive migration, factual local metrics, failure/recovery UI, and secret-pattern scan.
- One-command setup and verification scripts plus threat model, security review, demo, and real-user test protocol.

## Tested

- `python packages/evals/run.py`: both configurations passed 12/12 simulator tasks; 0 policy violations; 3/3 recovery tasks passed.
- `.\scripts\setup.ps1`: passed on 2026-08-13.
- `.\scripts\verify.ps1`: passed on 2026-08-13; 29 tests, Ruff, strict mypy over 28 source files, secret scan, both eval suites, npm clean install, TypeScript check/build, and diff check.
- `npm run check` and `npm run build`: passed on 2026-08-13.
- HTTP smoke test: health `ok`, connector `simulated`, terminal state `succeeded`, verification passed, 7 events.
- `python packages/evals/run_threedsmax.py`: 7/7 simulator tasks passed; no Autodesk application used.

## Simulated

- Room-boundary execution through `AutoCadSimulator`; synthetic document only.

## Blocked external verification

- AutoCAD and 3ds Max are not installed or detectable on this machine.
- No licensed Autodesk SDK/runtime or disposable application fixture is available.
- No model-provider credentials were requested or used.

## Next action

The final local completion gate passed. Seek external Autodesk/runtime/user authority only in a future session; do not reinterpret simulator evidence as clearing those blockers.
