# Verification Guide

## Phase 0

The supported full command from the repository root is:

```powershell
.\scripts\verify.ps1
```

It writes fresh evaluation output under ignored `artifacts/verification` so normal validation does not modify committed evidence. Its expanded steps are:

```powershell
git status --short
rg --files
rg -n "TODO|TBD|production-ready|fully autonomous" README.md docs
```

Inspect Markdown links and confirm status statements match the repository. There are no executable tests or builds in Phase 0.

## Automated validation

From the repository root:

```powershell
$env:PYTHONPATH='apps/orchestrator/src;.'
python -m compileall -q apps/orchestrator/src connectors/autocad tests
python -m ruff check apps/orchestrator/src connectors packages/evals/run.py packages/evals/run_threedsmax.py tests
python -m mypy apps/orchestrator/src connectors packages/evals/run.py packages/evals/run_threedsmax.py tests
python -m unittest discover -s tests -v
python scripts/check_secrets.py
python packages/evals/run.py --output-dir artifacts/verification/autocad
python packages/evals/run_threedsmax.py --output-dir artifacts/verification/threedsmax
cd apps/extension-ui
npm ci
npm run check
npm run build
```

The durable recovery test injects a process-style crash after the simulator applies a write but before the orchestrator receives a result. A restarted service finds the deterministic operation id through a fresh connector inspection, verifies it, and confirms the entity count remains one. This proves local recovery behavior against the simulator only.

The HTTP smoke test starts `ThreadingHTTPServer` on an ephemeral loopback port in the same Python process, calls `/health` and `/runs/room-boundary`, asserts `connector_mode == simulated`, `state == succeeded`, and `verification.passed == true`, then shuts down the server. Opt-in Autodesk tests remain separate and fail clearly when their host application is unavailable.

## External AutoCAD verification

The exact manual/opt-in procedure will be committed with the connector. It must use a synthetic disposable drawing, record the AutoCAD version, verify the pre/post fingerprints, exercise undo, and preserve a raw trace identifying connector mode as `real`.
