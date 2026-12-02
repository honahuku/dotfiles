$ErrorActionPreference = 'Stop'

$repoRoot = Split-Path -Parent $PSScriptRoot
$tempLockPath = Join-Path ([IO.Path]::GetTempPath()) ('vendir-windows-' + [guid]::NewGuid().ToString('N') + '.lock.yml')

try {
    & aqua -c (Join-Path $repoRoot 'aqua.yaml') exec -- vendir sync --lock-file $tempLockPath
    if ($LASTEXITCODE -ne 0) {
        exit $LASTEXITCODE
    }
}
finally {
    if (Test-Path -LiteralPath $tempLockPath) {
        Remove-Item -LiteralPath $tempLockPath
    }
}
