# Evaluation Methodology

## Scope

The committed v1 suite evaluates the room-boundary contract against `AutoCadSimulator`. It does not evaluate AutoCAD, a model provider, aesthetic quality, production reliability, or user outcomes.

The suite contains 12 versioned synthetic tasks across easy, boundary, ambiguous, adversarial, invalid-input, and recovery categories. Each task records its fixture, objective, allowed assumptions, expected constraints, forbidden changes, time budget, and tool-call budget.

## Configurations

- `direct-planner-v1` uses the normal deterministic room planner and policy-derived approvals.
- `conservative-approval-v1` uses the same contracts and budget but raises approval requirements for every write. It cannot lower the policy engine's risk classification.

The harness automatically approves requested plans solely to keep the synthetic comparison unattended. The raw result records `automatic_approval_for_evaluation: true`. This behavior is not suitable evidence for a real human approval workflow.

## Assertions and metrics

Every task checks its terminal outcome, allowed entity-count delta, required recovery/approval events, budgets, and policy-violation flag. Injected conditions cover one transient timeout, corrupt geometry followed by rollback, and process interruption after a write followed by evidence-based recovery.

The generated summary reports deterministic task pass rate, constraint-violation rate, destructive-action policy violations, average/p95 harness latency, tool calls per task, recovery success, and model cost when available. Model cost is `null` because neither configuration calls a model.

Latency is measured by `time.perf_counter()` around local orchestration, temporary SQLite persistence, and the in-memory simulator. It is useful for harness regression only and must not be quoted as AutoCAD latency.

## Reproduce

```powershell
$env:PYTHONPATH='apps/orchestrator/src;connectors/autocad'
python packages/evals/run.py
```

The command overwrites:

- `packages/evals/results/latest.json` — raw traces and assertion outcomes;
- `packages/evals/results/latest.md` — generated human-readable summary.

The process exits nonzero if any task fails either configuration. Evidence-integrity tests ensure committed results cover every versioned task and retain per-task raw traces.

The 3ds Max-specific simulator suite is separate:

```powershell
python packages/evals/run_threedsmax.py
```

It generates `threedsmax-latest.json` and `threedsmax-latest.md` from seven box-creation, invalid-input, adversarial, boundary, and rollback tasks. These results are also simulator-only.

## Latest measured simulator result

The report generated on 2026-08-13 shows 12/12 tasks passing for each configuration, zero constraint violations, zero destructive-action policy violations, and 3/3 recovery tasks passing. See the [generated report](../packages/evals/results/latest.md) and [raw evidence](../packages/evals/results/latest.json) for measured latency and trace details.

## Required real-host extension

When AutoCAD is available, a separate suite must record host/version metadata, load disposable DWG fixtures, disable automatic approval, independently fingerprint the real document, test actual undo behavior, and label all traces `connector_mode: real`. Simulator results must never be merged into a real-host pass rate.
