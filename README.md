# ArchOS

ArchOS is an experimental, safety-oriented assistant for bounded drafting and scene-editing tasks in an already-open Autodesk application. It is intended for architects and interior designers who need proposed actions to be inspectable, approved when risky, auditable, and verified against document state.

## Current status

All independently achievable work through Phase 6 is locally verified. The room-boundary and box slices work only against explicitly labelled deterministic simulators. No Autodesk workflow has been externally verified because this machine does not have AutoCAD or 3ds Max installed, and no real-user study has been performed. See [implementation status](docs/implementation-status.md) for the evidence behind every status claim.

| Capability | Status |
|---|---|
| Repository/current-state audit | Verified locally |
| Room-boundary contracts, planning, policy, and verification | Verified locally |
| AutoCAD connector simulator | Verified locally; not an Autodesk integration |
| Real AutoCAD connector | Blocked; external runtime unavailable |
| Durable SQLite runs/events, cancellation, retry audit, recovery, and document leases | Verified locally |
| Exact-plan approval and simulated rollback policy | Verified locally |
| 12-task deterministic simulator evaluation, two configurations | Verified locally |
| 3ds Max box contract, simulator, inspector, and 7-task evaluation | Verified locally; real adapter blocked |

## Intended architecture

```mermaid
flowchart LR
    U["Designer"] --> UI["TypeScript UI"]
    UI --> O["Python orchestrator"]
    O --> P["Policy engine"]
    O --> D["Durable run store"]
    O --> C["Versioned connector protocol"]
    C --> A["AutoCAD adapter"]
    C --> M["3ds Max adapter"]
    A --> V["Independent state inspector"]
    M --> V
    V --> O
    O --> E["Audit events and evaluations"]
```

The Autodesk adapters remain separate from planning and persistence. A successful tool return is not treated as task success until a postcondition inspector confirms the requested state.

## Quick start

Requirements: Python 3.11+ and Node.js 22+.

```powershell
# One-time local development setup
.\scripts\setup.ps1

# Terminal 1, from the repository root
$env:PYTHONPATH='apps/orchestrator/src;.'
python -m archos.api

# Terminal 2
cd apps/extension-ui
npm ci
npm run build
python -m http.server 8080
```

Open `http://127.0.0.1:8080`. The UI and API clearly report `connector_mode: simulated`; the demo does not connect to AutoCAD. Local run data is stored in ignored `data/archos.db` unless `ARCHOS_DB_PATH` is set.

For approval tokens that remain valid across API restarts, set `ARCHOS_APPROVAL_KEY` to a private random value of at least 32 bytes. Without it, the local API uses an ephemeral key; this is safer for a demo and deliberately invalidates outstanding tokens on restart.

Run the complete local gate with `.\scripts\verify.ps1`. The API binds to loopback and accepts browser mutations only from `ARCHOS_ALLOWED_ORIGINS` (default `http://127.0.0.1:8080`). `/metrics` exposes factual local counters and timing aggregates without prompt or file content.

## Safety model

Actions are classified as `read`, `reversible_write`, `destructive_write`, or `external_side_effect`. Policy code—not a model response—requires an exact-plan approval for destructive and external actions. Approval capabilities are signed, short-lived, and bound to run id, plan version, and plan hash. Writes capture document identity and a recoverable checkpoint, then undergo independent verification; failed verification triggers rollback and verifies the restored fingerprint where the connector supports it.

## Evaluation methodology

The AutoCAD-boundary simulator suite contains 12 easy, boundary, ambiguous, adversarial, invalid, and recovery tasks. On 2026-08-13, both same-budget deterministic configurations passed 12/12 tasks with zero recorded policy violations and all 3 recovery tasks passing. The separate 3ds Max box simulator suite passed 7/7 tasks. These are simulator results, not Autodesk or model benchmarks. See the [methodology](docs/evaluation.md), [AutoCAD-oriented report](packages/evals/results/latest.md), and [3ds Max-oriented report](packages/evals/results/threedsmax-latest.md).

## Limitations and non-goals

- The local demo mutates only in-memory synthetic state and resets when the API exits.
- No real Autodesk integration has been executed in this environment.
- No reliability, latency, cost, or task-pass benchmark is claimed.
- ArchOS does not make objective claims about aesthetic quality.
- Revit, arbitrary in-process code execution, foundation-model training, billing, and community tool marketplaces are outside version 1.

## Project history

ArchOS was initially developed and locally verified in August 2026 as a safety-oriented Autodesk workflow experiment. The codebase was organized for clean GitHub publication later that month.

## Documentation

- [Current-state architecture](docs/architecture/current-state.md)
- [Implementation status](docs/implementation-status.md)
- [Roadmap](docs/roadmap.md)
- [Verification](docs/verification.md)
- [Evaluation methodology](docs/evaluation.md)
- [3ds Max integration status and real-host procedure](docs/integrations/threedsmax.md)
- [Threat model](docs/security/threat-model.md)
- [Security review](docs/security/security-review.md)
- [Local demonstration](docs/demo.md)
- [Blocked real-user workflow protocol](docs/user-workflow-test.md)
- [Completion report](docs/completion-report.md)
- [Architecture decisions](docs/adr/README.md)
- [Changelog](CHANGELOG.md)
- [License decision](LICENSE.md)
