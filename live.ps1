[CmdletBinding()]
param([switch]$CheckOnly, [switch]$Probe, [switch]$Refresh)
$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    if (-not (Get-Command node.exe -ErrorAction SilentlyContinue) -or
        -not (Get-Command npm.cmd -ErrorAction SilentlyContinue)) {
        throw 'Install Node.js 22.13+ and npm, then open a fresh PowerShell window.'
    }
    $python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
    if (-not (Test-Path $python)) {
        if (Get-Command py.exe -ErrorAction SilentlyContinue) {
            & py.exe -3.12 -m venv .venv
        } else {
            & python.exe -m venv .venv
        }
        if ($LASTEXITCODE -ne 0) { throw 'Install Python 3.12 with venv.' }
    }
    & $python -c 'import sys; sys.exit(sys.version_info[:2] != (3,12))'
    if ($LASTEXITCODE -ne 0) { throw 'Clarity requires a Python 3.12 .venv.' }
    $marker = Join-Path $PSScriptRoot '.venv\clarity-requirements.sha256'
    $hash = (Get-FileHash backend\requirements.txt -Algorithm SHA256).Hash
    if ($Refresh -or -not (Test-Path $marker) -or ((Get-Content $marker -Raw).Trim() -ne $hash)) {
        Write-Host 'Installing dependencies in .venv...'
        & $python -m pip install --disable-pip-version-check -r backend\requirements.txt *> $null
        if ($LASTEXITCODE -ne 0) { throw 'pip failed. Check package index access and Python 3.12.' }
        Set-Content -Path $marker -Value $hash -Encoding ascii
    }
    $options = @()
    if ($Probe) { $options += '--probe' }
    if ($CheckOnly) { $options += '--check-only' }
    if ($Refresh) { $options += '--refresh' }
    & $python live_doctor.py @options
    if ($LASTEXITCODE -ne 0) { throw 'Clarity checks failed. See docs/live-setup.md.' }
} finally {
    Pop-Location
}
