# Current-State Architecture

Date: 2026-08-13

## Audit scope and evidence

Before Phase 0, the repository contained only `ARCHOS_AGENTS.md`, which was renamed to the required `AGENTS.md` without content changes. There was no Git repository, source code, package manifest, test, build, configuration, or other documentation to preserve.

Observed local toolchain:

- Windows 10 (build reported by .NET runtime: 10.0.19045)
- Node.js 22.15.0 and npm 11.3.0
- Python 3.13.12
- .NET SDK 9.0.203

No `C:\Program Files\Autodesk` or `C:\Program Files (x86)\Autodesk` directory, AutoCAD/3ds Max uninstall registration, or running `acad`/`3dsmax` process was detected. A real Autodesk integration therefore cannot be built or externally validated on this machine without Autodesk software and its licensed SDK/runtime.

## Historical baseline

There were no existing build or test commands at Phase 0. That historical baseline is not evidence for current capability; current validation is documented in `docs/verification.md` and `docs/implementation-status.md`.

## Current implemented system

The repository now contains:

- a Python room-boundary orchestrator with typed plans, policy-derived risk, signed exact-plan approvals, durable SQLite snapshots/events, cancellation, retries, deadlines, document leases, recovery, independent verification, rollback, and local metrics;
- a deterministic AutoCAD contract simulator and a separate deterministic 3ds Max box/scene simulator, both unmistakably labelled `simulated`;
- a TypeScript UI for requests, plan/risk review, approval, progress, verification assertions, errors, recovery guidance, and traces;
- versioned JSON schemas, 12 AutoCAD-oriented tasks, 7 3ds Max-oriented tasks, generated reports, and committed raw trace evidence;
- setup/verification automation, ADRs, threat model, security review, demonstration, limitations, and external verification procedures.

```mermaid
flowchart LR
    UI["TypeScript local UI"] -->|"origin-checked JSON"| API["Python loopback API"]
    API --> R["Durable run state machine"]
    R --> P["Policy + exact-plan approvals"]
    R --> DB["SQLite snapshots, events, leases"]
    R --> AC["AutoCAD connector contract"]
    R --> MX["3ds Max connector contract"]
    AC --> AS["AutoCAD simulator"]
    MX --> MS["3ds Max simulator"]
    AS --> V["Independent inspectors"]
    MS --> V
    V --> R
    R --> EV["Raw traces, metrics, evaluations"]
```

No real Autodesk adapter exists in this environment. Simulators are development/evaluation infrastructure and do not satisfy the real vertical-slice criteria.

## Target boundaries

The first implementation will preserve three process boundaries:

1. A TypeScript browser UI submits a bounded request, renders the proposed plan, gathers approval, and displays progress and the final trace.
2. A Python orchestration service owns run state, schemas, approval checks, persistence, retries, cancellation, verification, and audit events.
3. An AutoCAD connector process exposes explicit versioned tools and document inspectors. Autodesk API types do not cross this boundary.

The connector transport will use JSON messages with versioned request and response envelopes. A deterministic fake connector may implement the same contract for automated tests, but it must be labelled as simulated and cannot satisfy real-integration acceptance criteria.

## First vertical slice

### User outcome

In an already-open AutoCAD document, create a rectangular room boundary from an explicitly supplied width, depth, origin, layer name, and drawing units, then verify its geometry and provenance.

### Proposed flow

1. Inspect the active application, document identifier, units, coordinate system, and target layer state.
2. Accept a bounded `create_room_boundary` request with millimetre dimensions and origin.
3. Create a versioned plan containing facts, assumptions, one checkpointed write action, postconditions, risk, and rollback data.
4. Classify creation as `reversible_write`; require approval only if policy detects a collision, layer overwrite, unit mismatch, or other escalation.
5. Capture an AutoCAD undo mark and document fingerprint.
6. Invoke a schema-validated connector tool that creates one closed lightweight polyline on the target layer with an operation id stored as metadata where supported.
7. Reinspect the document through a read tool rather than trusting the write response.
8. Verify document identity, layer, closure, four vertices, expected coordinates, width/depth within tolerance, no forbidden object changes, and operation correlation.
9. Render terminal state and the correlated event trace in the UI.

### Smallest real AutoCAD operation

The simulator supports `document.inspect_active` and `geometry.create_closed_polyline`. The corresponding real operations remain the smallest useful AutoCAD adapter target and are externally blocked.

### Acceptance criteria

Automated local criteria (verified):

- Boundary request, plan, tool, event, and result payloads reject unknown/invalid fields at the service boundary.
- The state machine follows legal transitions and records append-only events.
- The policy engine cannot be overridden by planner-provided risk.
- A deterministic fake connector executes the same contract for integration tests and is visibly marked `simulated`.
- Independent verification fails on the wrong document, units, layer, vertex count, coordinates, closure, or unexpected mutations.
- Cancellation before execution prevents the write; restart recovery does not silently repeat a completed operation id.
- The UI shows the plan version, approval state, execution state, verification assertions, connector mode, and trace.

External AutoCAD criteria (still blocked in this environment):

- An opt-in test connects to a licensed, already-open AutoCAD instance.
- `document.inspect_active` reports the real active document and millimetre units.
- `geometry.create_closed_polyline` creates exactly one expected entity after a real undo mark.
- A fresh read through AutoCAD independently confirms all geometric postconditions and forbidden-change checks.
- AutoCAD undo returns the fixture to its pre-run fingerprint.
- The captured trace is labelled `real`; no fake connector result is used as proof.

## Dependencies and external requirements

- Licensed supported AutoCAD installation and permitted SDK/runtime access for real connector compilation and verification.
- A disposable synthetic DWG fixture; no customer or production drawing.
- 3ds Max and its SDK/runtime only when Phase 5 begins.
- Model-provider credentials are optional for later provider tests; deterministic planning must remain available for local evaluation and must not be presented as model performance.

## Risks

- AutoCAD process/SDK version compatibility and thread-affinity requirements need testing in the real host.
- Operation id persistence inside DWG metadata may require an alternative keyed store if unsupported.
- Undo behavior, document locking, command context, and crash recovery cannot be proven without the application.
- Geometry tolerances must be unit-aware and fixed in fixtures.
