param(
    [ValidateSet('Preflight','Smoke','Full','News','Compare')][string]$Mode='Preflight',
    [string]$ReportPath,
    [switch]$AllowProviderRequests,
    [switch]$Resume,
    [ValidateRange(1,720)][int]$MaxMinutes=180,
    [string]$Baseline,
    [string]$Candidate
)
$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
$python=Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (!(Test-Path $python)) { $python=Join-Path $PSScriptRoot 'backend\.venv\Scripts\python.exe' }
if (!(Test-Path $python)) { $python='python' }
if (!$ReportPath) { $ReportPath=Join-Path $PSScriptRoot ('acceptance_reports\v81-'+$Mode.ToLower()+'-'+(Get-Date -Format 'yyyyMMdd-HHmmss')+'.json') }
$cli=@('backend/v81_acceptance.py','--mode',$Mode,'--report',$ReportPath,'--max-minutes',"$MaxMinutes")
if ($AllowProviderRequests) { $cli += '--allow-provider-requests' }
if ($Resume) { $cli += '--resume' }
if ($Baseline) { $cli += @('--baseline',$Baseline) }
if ($Candidate) { $cli += @('--candidate',$Candidate) }
$env:PYTHONUTF8='1'
& $python @cli
exit $LASTEXITCODE
