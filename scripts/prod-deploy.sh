#!/bin/bash
# ============================================================
# ANI News Intelligence - 프로덕션 배포 스크립트 (EC2)
# 사용법: bash scripts/prod-deploy.sh [--full]
#   기본: core 프로필만
#   --full: 전체 서비스 (core + pipeline + monitoring + cicd)
# ============================================================

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "${SCRIPT_DIR}")"

cd "${PROJECT_DIR}"

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

echo -e "${GREEN}=== ANI News Intelligence 프로덕션 배포 ===${NC}"

# .env 파일 확인
if [ ! -f ".env" ]; then
    echo -e "${RED}[오류] .env 파일이 없습니다. .env.prod.example에서 복사 후 시크릿을 설정하세요.${NC}"
    echo "  cp .env.prod.example .env"
    exit 1
fi

# 프로필 결정
PROFILES="--profile core"

if [ "$1" = "--full" ]; then
    PROFILES="--profile core --profile pipeline --profile monitoring --profile cicd"
    echo -e "${GREEN}[모드] 전체 서비스${NC}"
else
    echo -e "${GREEN}[모드] 핵심 서비스 (core)${NC}"
fi

COMPOSE_CMD="docker compose -f docker-compose.yml -f docker-compose.prod.yml ${PROFILES}"

# 최신 코드 가져오기
echo -e "${GREEN}[1/5] 소스 코드 업데이트${NC}"
git pull origin main

# SSL 인증서 확인
if [ ! -d "/etc/letsencrypt/live" ] && [ ! -f "scripts/init-ssl.sh" ]; then
    echo -e "${YELLOW}[경고] SSL 인증서가 없습니다. scripts/init-ssl.sh를 먼저 실행하세요.${NC}"
fi

# 이미지 빌드
echo -e "${GREEN}[2/5] Docker 이미지 빌드${NC}"
${COMPOSE_CMD} build --parallel

# 마이그레이션
echo -e "${GREEN}[3/5] 데이터베이스 마이그레이션${NC}"
${COMPOSE_CMD} run --rm backend python manage.py migrate --noinput

# 배포
echo -e "${GREEN}[4/5] 서비스 배포${NC}"
${COMPOSE_CMD} up -d --remove-orphans

# 헬스체크
echo -e "${GREEN}[5/5] 헬스체크${NC}"
sleep 15
for i in 1 2 3 4 5; do
    if curl -sf http://localhost/api/v1/health/ready/ > /dev/null 2>&1; then
        echo -e "${GREEN}[성공] 헬스체크 통과${NC}"
        break
    fi
    echo -e "${YELLOW}[대기] 헬스체크 재시도 ($i/5)...${NC}"
    sleep 10
done

# 미사용 이미지 정리
echo -e "${GREEN}[정리] 미사용 Docker 이미지 정리${NC}"
docker image prune -f --filter "until=24h"

echo -e "${GREEN}=== 배포 완료 ===${NC}"
echo -e "${GREEN}서비스 상태: docker compose -f docker-compose.yml -f docker-compose.prod.yml ps${NC}"
