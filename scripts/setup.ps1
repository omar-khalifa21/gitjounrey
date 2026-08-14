[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$repository = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path

Push-Location $repository
try {
    python -c "import sys; assert sys.version_info >= (3, 11), 'Python 3.11+ is required'"
    python -m pip install --disable-pip-version-check -r requirements-dev.txt
    Push-Location (Join-Path $repository 'apps\extension-ui')
    try {
        npm ci --ignore-scripts --no-audit --no-fund
    }
    finally {
        Pop-Location
    }
    Write-Host 'ArchOS local development dependencies are installed.'
    Write-Host 'No Autodesk software, API credential, or approval signing key was installed.'
}
finally {
    Pop-Location
}
