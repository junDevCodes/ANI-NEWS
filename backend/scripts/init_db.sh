#!/bin/bash
# ============================================================
# PostgreSQL 초기화 스크립트
# pgvector 확장 활성화 + Django 마이그레이션 실행
# ============================================================

set -e

# 색상 정의
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$(dirname "$SCRIPT_DIR")"

echo -e "${GREEN}[DB 초기화] PostgreSQL 초기화 시작${NC}"

# PostgreSQL 컨테이너 대기
echo "PostgreSQL 연결 대기 중..."
MAX_RETRIES=30
RETRY=0
until docker exec ani-postgres pg_isready -U "${POSTGRES_USER:-ssafy}" -d "${POSTGRES_DB:-custom_news}" > /dev/null 2>&1; do
    RETRY=$((RETRY + 1))
    if [ $RETRY -ge $MAX_RETRIES ]; then
        echo -e "${RED}[오류] PostgreSQL 연결 시간 초과 (${MAX_RETRIES}회 시도)${NC}"
        exit 1
    fi
    echo "  대기 중... ($RETRY/$MAX_RETRIES)"
    sleep 2
done
echo -e "${GREEN}  PostgreSQL 연결 완료${NC}"

# pgvector 확장 활성화 확인
echo "pgvector 확장 확인 중..."
docker exec ani-postgres psql -U "${POSTGRES_USER:-ssafy}" -d "${POSTGRES_DB:-custom_news}" \
    -c "CREATE EXTENSION IF NOT EXISTS vector;" \
    -c "CREATE EXTENSION IF NOT EXISTS pg_trgm;" \
    > /dev/null 2>&1
echo -e "${GREEN}  pgvector, pg_trgm 확장 활성화 완료${NC}"

# Django 마이그레이션 실행
echo "Django 마이그레이션 실행 중..."
cd "$BACKEND_DIR"
python manage.py migrate --no-input
echo -e "${GREEN}  마이그레이션 완료${NC}"

echo -e "${GREEN}[DB 초기화] 완료${NC}"
