# Local Demonstration

This demonstration uses synthetic in-memory connector state. It does not require or control Autodesk software.

## Setup and run

```powershell
.\scripts\setup.ps1

# Terminal 1
$env:PYTHONPATH='apps/orchestrator/src;.'
python -m archos.api

# Terminal 2
cd apps/extension-ui
python -m http.server 8080
```

Open `http://127.0.0.1:8080` and submit the default room boundary. Confirm:

- the page warns that the connector is simulated;
- terminal state is `succeeded`;
- plan version and policy risk are visible;
- every verification assertion passes;
- the trace contains inspection, checkpoint, tool, verification, and terminal events.

Change the layer to `0` to demonstrate approval. Confirm the plan pauses at `awaiting_approval`, then review and approve the exact plan. The trace should include `approval.issued` and `approval.accepted` before `execution.started`.

Visit `http://127.0.0.1:8765/metrics` for factual local run counters. These reset only when the configured SQLite data is removed; local data is ignored by Git.

## Recovery demonstration

Automated tests inject a timeout, process interruption after a write, corrupt geometry, stale approval, and invalid document/scene identity. Run the full verification script and inspect generated raw traces under `artifacts/verification`:

```powershell
.\scripts\verify.ps1
```

Do not present this demo as an Autodesk integration.
