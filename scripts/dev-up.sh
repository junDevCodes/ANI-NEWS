#!/bin/bash
# ============================================================
# ANI News Intelligence - 개발 환경 시작 스크립트 (Linux/Mac/Windows Git Bash)
# 사용법: bash scripts/dev-up.sh [--all]
#   기본: core 프로필만 (PG + Redis + ES + Backend + Frontend + Nginx)
#   --all: 전체 서비스 (+ Pipeline + Monitoring)
# ============================================================
# 동작 원리:
#   docker compose up (without -f) → docker-compose.override.yml 자동 로드
#   override 파일이 사설 레지스트리 이미지를 Docker Hub로 교체하고
#   Dockerfile의 REGISTRY_PREFIX ARG에 빈 문자열을 전달합니다.
#   → 프로덕션 환경에 전혀 영향 없음 (Jenkins는 -f 명시 사용)
# ============================================================

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "${SCRIPT_DIR}")"

cd "${PROJECT_DIR}"

# 색상 정의
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

echo -e "${GREEN}=== ANI News Intelligence 개발 환경 시작 ===${NC}"

# .env 파일 확인
if [ ! -f ".env" ]; then
    echo -e "${YELLOW}[경고] .env 파일이 없습니다. .env.example에서 복사합니다.${NC}"
    cp .env.example .env
    echo -e "${YELLOW}[안내] .env 파일을 열어 필요한 API 키를 설정하세요.${NC}"
fi

# docker-compose.override.yml 확인
if [ ! -f "docker-compose.override.yml" ]; then
    echo -e "${RED}[오류] docker-compose.override.yml 파일이 없습니다.${NC}"
    echo -e "${YELLOW}[안내] 이 파일이 없으면 사설 레지스트리 이미지를 pull 시도하여 실패합니다.${NC}"
    echo -e "${YELLOW}[안내] Git에서 최신 코드를 pull하거나 팀원에게 파일을 요청하세요.${NC}"
    exit 1
fi

# 프로필 결정
PROFILES="--profile core"

if [ "$1" = "--all" ]; then
    PROFILES="--profile core --profile pipeline --profile monitoring"
    echo -e "${GREEN}[모드] 전체 서비스 (core + pipeline + monitoring)${NC}"
else
    echo -e "${GREEN}[모드] 핵심 서비스 (core: PG + Redis + ES + Backend + Frontend + Nginx)${NC}"
    echo -e "${YELLOW}[팁] 전체 서비스: bash scripts/dev-up.sh --all${NC}"
fi

# Docker 실행 확인
if ! docker info > /dev/null 2>&1; then
    echo -e "${RED}[오류] Docker가 실행되고 있지 않습니다. Docker Desktop을 시작하세요.${NC}"
    exit 1
fi

# 서비스 시작 (override 자동 로드 → Docker Hub 이미지 사용)
echo -e "${GREEN}[시작] docker compose ${PROFILES} up --build${NC}"
echo -e "${YELLOW}[참고] Docker Hub에서 base 이미지를 pull합니다 (사설 레지스트리 불필요)${NC}"
docker compose ${PROFILES} up --build

echo -e "${GREEN}=== 서비스 종료 ===${NC}"
