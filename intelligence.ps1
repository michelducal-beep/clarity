[CmdletBinding()]
param(
 [ValidateSet('Check','Probe','Plan','Initialize','Resume','Pause','Status','Update','Validate','Backup','Restore','Report','Start','Stop','Cancel')]
 [string]$Mode='Start',
 [ValidateRange(1,500)][int]$Limit=10,
 [ValidateRange(0,5000)][int]$Budget=0,
 [ValidateRange(1,15)][int]$Years=1,
 [ValidateRange(1,90)][int]$Cycles=1,
 [ValidateRange(24,720)][int]$IntervalHours=24,
 [switch]$Seed,[switch]$Macro,[switch]$News,[switch]$Events,[string]$Source)
$ErrorActionPreference='Stop'
Push-Location $PSScriptRoot
try {
 if ($Mode -in 'Check','Probe','Start','Stop','Update','Backup','Restore') {
    & .\live.ps1 -Mode $Mode -Source $Source
    return
 }
 $python=Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
 if (-not (Test-Path $python)) { & .\live.ps1 -Mode Check }
 $options=@($Mode,'--limit',$Limit,'--budget',$Budget,'--years',$Years,'--cycles',$Cycles,'--interval-hours',$IntervalHours)
 if ($Seed) { $options+='--seed' }
 if ($Macro) { $options+='--macro' }
 if ($News) { $options+='--news' }
 if ($Events) { $options+='--events' }
 if ($Mode -in 'Initialize','Resume') {
    & $python factory_control.py Health
    if ($LASTEXITCODE -ne 0) {
        & .\live.ps1 -Mode Check
        $server=Start-Process -FilePath $python -ArgumentList 'live_doctor.py' -WorkingDirectory $PSScriptRoot -PassThru
        for ($i=0;$i -lt 90;$i++) {
            Start-Sleep -Seconds 2
            if ($server.HasExited) { throw 'Clarity server stopped. Check local diagnostics.' }
            & $python factory_control.py Health
            if ($LASTEXITCODE -eq 0) { break }
        }
        if ($LASTEXITCODE -ne 0) { throw 'Local API unavailable.' }
    }
 }
 & $python factory_control.py @options
 if ($LASTEXITCODE -ne 0) { throw 'Factory operation incomplete. Check server status.' }
} finally { Pop-Location }
