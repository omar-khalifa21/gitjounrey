# 3ds Max Integration Status and Verification

## Implemented locally

- Versioned `scene.create_box` request schema.
- Typed scene facts, box entity, tool-result, snapshot, and connector contracts.
- Deterministic simulator with scene fingerprinting, checkpoints, rollback, operation idempotency, deadlines, and changed-object reporting.
- Thin box workflow in the shared Python orchestrator using connector-agnostic checkpoint/execute/verify/rollback behavior.
- Independent post-write checks for scene identity, exactly one correlated object, object-count delta, name, world position, dimensions, and changed-object report.
- Seven host-specific simulator evaluation tasks with committed raw results.

None of these artifacts calls a 3ds Max API. They establish a tested boundary for a future real adapter.

## Real adapter work blocked here

This machine has no detectable 3ds Max installation, SDK/runtime, or running host process. The repository therefore contains no claim that checkpoint creation, box mutation, metadata correlation, inspection, or rollback works in 3ds Max.

## Required real-host verification

Use a licensed, supported 3ds Max version and a disposable synthetic `.max` fixture:

1. Record 3ds Max version, adapter build, system/display units, and fixture SHA-256 hash.
2. Open the fixture manually and confirm it is the active scene.
3. Start the adapter through the supported 3ds Max extension/plugin mechanism; do not enable arbitrary script execution.
4. Call the read-only inspector and confirm scene identity, units, coordinate system, fingerprint, and starting object count.
5. Submit one bounded box request with a unique operation id and capture an actual undo/checkpoint marker.
6. Confirm the adapter creates exactly one box on the 3ds Max host thread and returns only structured identifiers/state.
7. Invoke a fresh read-only inspection and independently verify name, world transform, dimensions, object-count delta, and operation correlation.
8. Repeat the exact operation id and prove no second object is created.
9. Inject a verification mismatch, invoke real undo/rollback, and confirm the original scene fingerprint and object count are restored.
10. Store a redacted raw trace labelled `connector_mode: real`; keep the synthetic `.max` fixture only if redistribution is permitted.

Do not merge these results with simulator metrics. A failure at any step keeps Phase 5 externally blocked.
