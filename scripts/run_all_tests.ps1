$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot

function Invoke-Step {
    param(
        [string]$Name,
        [scriptblock]$Action
    )

    Write-Host ""
    Write-Host "=== $Name START ===" -ForegroundColor Cyan
    & $Action
    Write-Host "=== $Name DONE ===" -ForegroundColor Green
}

Push-Location $root
try {
    Invoke-Step "Backend pytest" {
        python -m pytest backend -q
    }

    Invoke-Step "Pipeline pytest" {
        python -m pytest data-pipeline -q
    }

    Invoke-Step "Frontend type-check" {
        Push-Location "frontend"
        try {
            pnpm run type-check
        }
        finally {
            Pop-Location
        }
    }

    Invoke-Step "Frontend vitest" {
        Push-Location "frontend"
        try {
            pnpm run test -- --run
        }
        finally {
            Pop-Location
        }
    }

    Write-Host ""
    Write-Host "ALL TESTS PASSED" -ForegroundColor Green
}
finally {
    Pop-Location
}
