param([switch]$PublicSources,[switch]$Model,[switch]$HistoricalCorpus)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (!(Test-Path $python)) { $python = Join-Path $PSScriptRoot 'backend\.venv\Scripts\python.exe' }
if (!(Test-Path $python)) { $python = 'python' }
$cli = @('backend/news_v2_acceptance.py')
if ($PublicSources) { $cli += '--public-sources' }
if ($Model) { $cli += '--model' }
if ($HistoricalCorpus) { $cli += '--historical-corpus' }
& $python @cli
exit $LASTEXITCODE
