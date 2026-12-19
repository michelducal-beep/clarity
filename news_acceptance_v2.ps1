param([switch]$PublicSources,[switch]$Model,[switch]$HistoricalCorpus,[switch]$Quantitative,[switch]$QuantitativeModel)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (!(Test-Path $python)) { $python = Join-Path $PSScriptRoot 'backend\.venv\Scripts\python.exe' }
if (!(Test-Path $python)) { $python = 'python' }
$cli = @('backend/news_v2_acceptance.py')
if ($PublicSources) { $cli += '--public-sources' }
if ($Model) { $cli += '--model' }
if ($HistoricalCorpus) { $cli += '--historical-corpus' }
if ($Quantitative) { $cli += '--quantitative' }
if ($QuantitativeModel) { $cli += '--quantitative-model' }
& $python @cli
exit $LASTEXITCODE
