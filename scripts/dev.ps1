#!/usr/bin/env pwsh
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Push-Location $Root
try {
    if (Get-Command python -ErrorAction SilentlyContinue) {
        & python "$PSScriptRoot\dev.py" @args
        exit $LASTEXITCODE
    }
    if (Get-Command py -ErrorAction SilentlyContinue) {
        & py -3 "$PSScriptRoot\dev.py" @args
        exit $LASTEXITCODE
    }
    throw "Python 3 is required to run scripts/dev.py."
} finally {
    Pop-Location
}
