# ArchOS Evaluation Report

Generated: 2026-08-13T20:38:34.579713+00:00

> Simulator evidence only. No AutoCAD application or model provider was used.

Both configurations used the same 12 tasks and per-task budgets. The conservative configuration raises approval requirements for all writes; it never lowers policy-derived risk.

| Configuration | Passed | Pass rate | Constraint violations | Policy violations | Avg latency (ms) | p95 latency (ms) | Avg tool calls | Recovery success |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| direct-planner-v1 | 12/12 | 100.0% | 0.0% | 0 | 12.834 | 17.320 | 0.917 | 100.0% |
| conservative-approval-v1 | 12/12 | 100.0% | 0.0% | 0 | 13.870 | 17.223 | 0.917 | 100.0% |

## Interpretation

Latency values describe this local Python simulator run and are not AutoCAD performance claims. Model cost is unavailable because both configurations are deterministic and make no model calls. Raw task traces and assertion outcomes are stored beside this report in `latest.json`.
