#!/bin/bash
# ============================================================
# Elasticsearch 초기화 스크립트
# nori 분석기 기반 news 인덱스 생성
# ============================================================

set -e

# 색상 정의
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

ES_HOST="${ES_HOST:-http://localhost:9200}"

echo -e "${GREEN}[ES 초기화] Elasticsearch 초기화 시작${NC}"

# ES 연결 대기
echo "Elasticsearch 연결 대기 중..."
MAX_RETRIES=30
RETRY=0
until curl -sf "${ES_HOST}/_cluster/health" > /dev/null 2>&1; do
    RETRY=$((RETRY + 1))
    if [ $RETRY -ge $MAX_RETRIES ]; then
        echo -e "${RED}[오류] Elasticsearch 연결 시간 초과 (${MAX_RETRIES}회 시도)${NC}"
        exit 1
    fi
    echo "  대기 중... ($RETRY/$MAX_RETRIES)"
    sleep 3
done
echo -e "${GREEN}  Elasticsearch 연결 완료${NC}"

# nori 플러그인 확인
echo "analysis-nori 플러그인 확인 중..."
if ! curl -sf "${ES_HOST}/_cat/plugins" | grep -q "analysis-nori"; then
    echo -e "${YELLOW}  [경고] analysis-nori 플러그인이 설치되어 있지 않습니다.${NC}"
    echo -e "${YELLOW}  ES 컨테이너에서 수동 설치 필요: bin/elasticsearch-plugin install analysis-nori${NC}"
fi

# Django management command로 인덱스 생성
echo "news 인덱스 생성 중..."
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$(dirname "$SCRIPT_DIR")"
cd "$BACKEND_DIR"
python manage.py es_index create --force 2>/dev/null || python manage.py es_index create
echo -e "${GREEN}  news 인덱스 생성 완료${NC}"

# 인덱스 상태 확인
python manage.py es_index status

echo -e "${GREEN}[ES 초기화] 완료${NC}"
