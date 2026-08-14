# ArchOS — Codex Implementation Contract

## Purpose

Build ArchOS: a reliable agentic assistant that operates AutoCAD and 3ds Max through explicit tools, verifies the resulting scene, and makes risky actions reviewable and reversible.

This project began from a real interior-design workflow. Optimize for usefulness to an architect or interior designer, not for a generic chatbot demo. The product must complete bounded design tasks inside an already-open Autodesk application while preserving user control.

This file is the implementation authority for the repository. Read the entire repository and any more specific `AGENTS.md` files before changing code.

## Working rules

1. Inspect before editing. Map the existing packages, entry points, protocols, tests, and unfinished work.
2. Preserve working code and user changes. Do not replace the repository with a fresh scaffold unless it is genuinely empty.
3. Begin every substantial phase with a short plan and finish it with verification.
4. Keep `docs/implementation-status.md` current with completed, in-progress, blocked, and deferred items.
5. Record significant decisions in `docs/adr/`. Explain the alternatives and why the selected design fits this system.
6. Prefer a thin vertical slice over broad scaffolding. A real tool call that is planned, approved, executed, and verified is more valuable than ten empty modules.
7. Mocks belong only in tests and clearly labelled local demos. Never present a mock Autodesk connection as a real integration.
8. Do not invent benchmark numbers, users, reliability claims, or model improvements. Generate results only through committed, repeatable scripts.
9. Do not mention employers, job descriptions, or recruiting goals in product documentation.
10. Never commit secrets, Autodesk files without permission, model API keys, access tokens, or customer data.

## Product boundary

### Version 1 includes

- AutoCAD as the first production integration.
- 3ds Max after the AutoCAD vertical slice and evaluation harness work.
- A TypeScript user interface for chat, plans, approvals, progress, and run history.
- A Python orchestration service.
- Explicit tool schemas exposed by application connectors.
- Durable runs, checkpoints, retries, cancellation, and recovery.
- Deterministic verification using scene/document state where possible.
- Model-provider abstraction and basic task-based routing.
- Safety policies, audit logs, observability, and repeatable evaluations.

### Version 1 excludes

- Revit support.
- Autonomous aesthetic judgment presented as objective truth.
- Training a foundation model.
- A marketplace of community tools.
- Multi-tenant billing.
- Arbitrary code execution inside Autodesk processes.
- Replacing the designer's creative decisions.

Do not expand into excluded scope until all core acceptance criteria pass.

## Preferred architecture

Adapt this layout to existing code instead of forcing a rewrite:

```text
apps/
  extension-ui/          TypeScript UI
  orchestrator/          Python API and agent runtime
connectors/
  autocad/               AutoCAD adapter and tool server
  threedsmax/             3ds Max adapter and tool server
packages/
  contracts/             Versioned tool/event schemas
  policy/                Risk classification and approval rules
  evals/                 Task fixtures, assertions, runner, reports
  telemetry/             Shared tracing and metrics helpers
docs/
  adr/
  architecture/
  implementation-status.md
```

The UI, orchestrator, and Autodesk connectors must remain separable processes. Autodesk-specific APIs must not leak into the core planner or persistence layer.

## Runtime model

Represent every request as a durable run. Use an explicit state machine such as:

```text
created -> planning -> awaiting_approval -> executing -> verifying
        -> failed | cancelled | succeeded
```

Persist state transitions and append-only run events. A restarted orchestrator must reconstruct the current state without guessing.

Each plan contains:

- user objective;
- observed document/scene facts;
- assumptions;
- ordered tool actions;
- expected postconditions;
- risk level for every action;
- approval requirements;
- rollback/checkpoint strategy;
- verification assertions.

Tools must use versioned structured schemas. Reject invalid arguments before reaching Autodesk. Return structured success, error, changed-object identifiers, and observable post-state.

## Safety model

Classify actions at minimum as:

- `read`: inspection only;
- `reversible_write`: checkpointed change with automatic undo path;
- `destructive_write`: deletion, overwrite, irreversible conversion, or broad mutation;
- `external_side_effect`: export, upload, network operation, or action outside the open document.

Require explicit approval for destructive or external actions. Enforce policy in code outside the language model. The model may propose an action but may not lower its risk classification.

Before a write:

1. Verify the active application and document identity.
2. Validate units, coordinate system, selection scope, and required objects.
3. Create or reference a recoverable checkpoint.
4. Record the planned tool call.
5. Apply the approval policy.

After a write, inspect the actual scene and evaluate postconditions. Do not equate a successful tool response with a successfully completed user task.

## Evaluation system

Evaluation is part of the product, not a final polish phase.

Create versioned tasks with:

- fixture or starting scene;
- natural-language objective;
- allowed assumptions;
- expected geometric/document constraints;
- forbidden changes;
- deterministic assertions;
- optional human aesthetic rubric;
- time and tool-call budgets.

Start with 10 AutoCAD tasks and grow toward at least 30 meaningful tasks. Include easy, ambiguous, adversarial, recovery, and multi-step cases.

Report at minimum:

- deterministic task pass rate;
- constraint violation rate;
- destructive-action policy violations;
- average and p95 latency;
- tool calls per task;
- model cost when available;
- recovery success after injected tool failures.

Keep deterministic geometry assertions separate from subjective human ratings. Store raw run traces so results can be reproduced and investigated.

## Observability

Instrument request, planning, approval, tool execution, verification, persistence, and model calls with correlated traces. Export useful metrics and structured logs without leaking prompts, file contents, or credentials by default.

Minimum metrics:

- run counts by terminal state;
- phase latency;
- tool latency/error rate;
- retry counts;
- policy denials;
- verification failures;
- tokens and estimated model cost;
- connector availability.

## Implementation milestones

### Phase 0 — Repository audit

- Produce `docs/architecture/current-state.md`.
- Produce/update `docs/implementation-status.md`.
- Run all existing tests and builds.
- Identify the smallest real AutoCAD operation already supported.
- Do not refactor until the current behavior is understood.

### Phase 1 — Real vertical slice

Implement one end-to-end task:

1. inspect the active AutoCAD document;
2. accept a bounded request;
3. produce a structured plan;
4. request approval when required;
5. execute a real connector tool;
6. inspect resulting document state;
7. verify explicit assertions;
8. display the result and trace in the UI.

The first slice may be simple, such as creating a dimensioned room boundary, but it must use the real integration.

### Phase 2 — Durable execution

- Persist runs and events.
- Add cancellation, timeouts, retry classification, and restart recovery.
- Make tool calls idempotent where feasible.
- Add concurrency protection for the same open document.

### Phase 3 — Policy and rollback

- Implement risk classification outside the model.
- Add approval tokens tied to an exact plan version.
- Add AutoCAD undo/checkpoint integration.
- Add tests proving that stale approval cannot authorize a changed plan.

### Phase 4 — Evaluation harness

- Add fixture loading and deterministic inspectors.
- Commit the initial task set.
- Add reproducible evaluation commands and machine-readable results.
- Compare at least two planner/tool-interface configurations under the same budget.

### Phase 5 — 3ds Max adapter

- Reuse shared contracts and runtime behavior.
- Add a minimal real 3ds Max vertical slice.
- Add 3ds Max-specific inspectors and evaluation tasks.
- Do not duplicate orchestration logic inside the connector.

### Phase 6 — Product hardening

- Improve error explanations and recovery UI.
- Add installer/developer setup automation.
- Add security review and threat model.
- Add a short real-user workflow test and document resulting changes.

## Testing requirements

- Unit tests for schemas, state transitions, policy, and verification logic.
- Contract tests for connectors.
- Integration tests using deterministic fake connectors.
- Separate opt-in tests against real Autodesk applications.
- Restart recovery tests.
- Property-based tests for state-machine invariants where useful.
- End-to-end evaluation runner with stored raw outputs.

Every bug fix requires a regression test when technically possible.

## Repository presentation

The final README must remain factual and concise. Include:

- the real problem and intended user;
- a short demo using an actual Autodesk application;
- architecture diagram;
- safety and approval model;
- evaluation methodology and measured results;
- local development instructions;
- limitations and non-goals;
- links to ADRs and deeper technical documentation.

Do not use inflated claims such as “fully autonomous,” “production-grade,” or “revolutionary” unless narrowly defined and demonstrated.

## Definition of done

ArchOS version 1 is complete only when:

- at least one AutoCAD workflow operates through the real application end to end;
- all writes are schema-validated and audited;
- destructive actions cannot execute without valid approval;
- a run survives orchestrator restart without silent duplication;
- tool success is followed by independent postcondition verification;
- the evaluation suite runs from one documented command;
- benchmark claims are generated from committed scripts and raw results;
- the repository has passing automated tests and no committed secrets;
- setup, architecture, limitations, and recovery behavior are documented.

## First instruction to Codex

Start with Phase 0. Inspect the repository, run existing validation, and write the current-state and implementation-status documents. Then propose the smallest real AutoCAD vertical slice. Do not begin broad feature implementation until that slice and its acceptance test are precisely defined.
