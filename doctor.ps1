$ErrorActionPreference = 'Stop'
foreach ($name in @('py', 'python', 'python3')) {
    $cmd = Get-Command $name -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($cmd) {
        $prefix = @()
        if ($name -eq 'py') { $prefix = @('-3') }
        & $cmd.Source @prefix -c 'import sys; sys.exit(sys.version_info < (3, 10))'
        if ($LASTEXITCODE -eq 0) {
            & $cmd.Source @prefix (Join-Path $PSScriptRoot 'setup_demo.py') doctor
            exit $LASTEXITCODE
        }
    }
}
throw 'Wymagany Python 3.10+ (zalecany 3.12). Sprawdz PATH.'
