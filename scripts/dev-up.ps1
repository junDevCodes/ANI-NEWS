# ============================================================
# ANI News Intelligence - 개발 환경 시작 스크립트 (Windows PowerShell)
# 사용법: .\scripts\dev-up.ps1 [-All]
#   기본: core 프로필만 (PG + Redis + ES + Backend + Frontend + Nginx)
#   -All: 전체 서비스 (+ Pipeline + Monitoring)
# ============================================================

param(
    [switch]$All
)

$ErrorActionPreference = "Stop"

# 프로젝트 루트로 이동
$ProjectDir = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $ProjectDir

Write-Host "=== ANI News Intelligence 개발 환경 시작 ===" -ForegroundColor Green

# .env 파일 확인
if (-not (Test-Path ".env")) {
    Write-Host "[경고] .env 파일이 없습니다. .env.example에서 복사합니다." -ForegroundColor Yellow
    Copy-Item ".env.example" ".env"
    Write-Host "[안내] .env 파일을 열어 필요한 API 키를 설정하세요." -ForegroundColor Yellow
}

# 프로필 결정
$Profiles = "--profile core"

if ($All) {
    $Profiles = "--profile core --profile pipeline --profile monitoring"
    Write-Host "[모드] 전체 서비스 (core + pipeline + monitoring)" -ForegroundColor Green
} else {
    Write-Host "[모드] 핵심 서비스 (core: PG + Redis + ES + Backend + Frontend + Nginx)" -ForegroundColor Green
    Write-Host "[팁] 전체 서비스: .\scripts\dev-up.ps1 -All" -ForegroundColor Yellow
}

# Docker 실행 확인
try {
    docker info 2>$null | Out-Null
} catch {
    Write-Host "[오류] Docker가 실행되고 있지 않습니다. Docker Desktop을 시작하세요." -ForegroundColor Red
    exit 1
}

# 서비스 시작
Write-Host "[시작] docker compose $Profiles up --build" -ForegroundColor Green
Invoke-Expression "docker compose $Profiles up --build"

Write-Host "=== 서비스 종료 ===" -ForegroundColor Green
