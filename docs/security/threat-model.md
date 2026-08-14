# Threat Model

Date: 2026-08-13

## Assets

- The designer's open Autodesk document/scene and undo history.
- Run plans, approvals, audit events, and local SQLite state.
- Model/provider credentials and approval signing key when configured.
- Potentially sensitive file names, geometry, prompts, and exports.
- Workstation availability and integrity of the Autodesk host process.

## Trust boundaries

```mermaid
flowchart LR
    B["Allowed local browser origin"] -->|"bounded JSON"| O["Loopback orchestrator"]
    O --> P["Policy and approval authority"]
    O --> S["Local SQLite store"]
    O -->|"versioned tool contract"| C["Autodesk connector process"]
    C --> H["Open Autodesk host/document"]
    X["Model provider (optional, not implemented)"] -. "untrusted proposals" .-> O
```

The browser, any future model output, connector responses, document state, and stored recovery state are all treated as potentially stale or malformed. Policy decisions and terminal success remain orchestrator responsibilities.

## Threats and current mitigations

| Threat | Mitigation | Residual risk / status |
|---|---|---|
| Malformed or injected tool arguments | Exact runtime field validation, bounded numbers/strings, versioned schemas, no arbitrary script tool | Real adapters must repeat validation at their host boundary |
| Model lowers action risk | Risk derived in policy code; conservative planners may raise but not lower it | Model integration is not implemented |
| Stale or replayed approval | HMAC signature, expiry, run id, plan version, canonical plan hash | Stable signing key management and user identity are deployment responsibilities |
| Browser CSRF against localhost | Loopback binding, explicit allowed-origin list, preflight handling, no wildcard CORS, JSON content type | A malicious local process is outside browser-origin protection |
| Duplicate write after lost response | Deterministic operation id, connector idempotency, inspect-before-recover; ambiguous recovery fails for manual review | Must be proven in each real Autodesk adapter |
| Wrong document/scene mutation | Expected identity/fingerprint checks before writes and independent post-write inspection | Host focus can still race; real adapter needs host locks/thread enforcement |
| Verification failure leaves damage | Pre-write checkpoint, rollback invocation, restored fingerprint/object count verification in simulators | Actual AutoCAD/3ds Max undo is unverified |
| Concurrent mutation | Expiring per-document SQLite lease | Suitable only for one workstation/database authority |
| Sensitive data in logs/traces | Structured events contain identifiers and facts, not prompt/file contents by default; secret-pattern scan | Operators must review future connector error strings and exports |
| Oversized request / denial of service | Body size limits and local-only binding | No rate limiter; local trusted-workstation assumption remains |
| Database disclosure/tampering | Data directory ignored; parameterized SQL; no secrets intentionally persisted | SQLite is not encrypted or authenticated at rest |
| Connector compromise | Separate process and explicit tools reduce blast radius | No OS sandbox or signed plugin is implemented |

## Security invariants

- A planner cannot directly execute a write or reduce its policy classification.
- Destructive/external actions require a current approval bound to exact plan content.
- No write proceeds without expected host/document identity, fingerprint, and checkpoint.
- A tool return is insufficient for success; a fresh inspector must satisfy postconditions.
- Recovery never repeats a write merely because its response is missing.
- Simulator evidence is never labelled as real-host evidence.

## Out of scope for the current local prototype

- Remote/multi-user access, authentication, authorization roles, TLS, and rate limiting.
- Production secret management and encrypted durable storage.
- OS sandboxing or code signing for Autodesk plugins.
- Vendor security review of a real connector build.
- Model prompt-injection defenses beyond the explicit tool/policy boundary because no model integration exists.
