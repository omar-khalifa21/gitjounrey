[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$repository = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$env:PYTHONPATH = "$repository\apps\orchestrator\src;$repository"
$artifactRoot = Join-Path $repository 'artifacts\verification'
New-Item -ItemType Directory -Force -Path $artifactRoot | Out-Null

Push-Location $repository
try {
    python -m compileall -q apps/orchestrator/src connectors packages/evals tests
    python -m ruff check apps/orchestrator/src connectors packages/evals/run.py packages/evals/run_threedsmax.py scripts/check_secrets.py tests
    python -m mypy apps/orchestrator/src connectors packages/evals/run.py packages/evals/run_threedsmax.py tests
    python -m unittest discover -s tests -v
    python scripts/check_secrets.py
    python packages/evals/run.py --output-dir (Join-Path $artifactRoot 'autocad')
    python packages/evals/run_threedsmax.py --output-dir (Join-Path $artifactRoot 'threedsmax')
    Push-Location (Join-Path $repository 'apps\extension-ui')
    try {
        npm ci --ignore-scripts --no-audit --no-fund
        npm run check
        npm run build
    }
    finally {
        Pop-Location
    }
    git diff --check
    if ($LASTEXITCODE -ne 0) { throw 'git diff --check failed' }
    Write-Host "Verification passed. Generated evaluation artifacts: $artifactRoot"
}
finally {
    Pop-Location
}
