#!/bin/bash
# ============================================================
# ANI News Intelligence - 통합 개발 환경 초기화 스크립트
#
# 사용법:
#   ./scripts/setup.sh           # 전체 초기화
#   ./scripts/setup.sh --skip-docker  # Docker 건너뛰기 (로컬 DB 사용)
#   ./scripts/setup.sh --reset       # 기존 데이터 초기화 후 재설정
# ============================================================

set -e

# 색상 정의
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
BLUE='\033[0;34m'
NC='\033[0m'

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$(dirname "$SCRIPT_DIR")"
PROJECT_DIR="$(dirname "$BACKEND_DIR")"

# 옵션 파싱
SKIP_DOCKER=false
RESET=false
for arg in "$@"; do
    case $arg in
        --skip-docker) SKIP_DOCKER=true ;;
        --reset) RESET=true ;;
    esac
done

echo -e "${BLUE}============================================${NC}"
echo -e "${BLUE} ANI News Intelligence 개발 환경 초기화${NC}"
echo -e "${BLUE}============================================${NC}"
echo ""

# ============================================================
# 1단계: Python 가상 환경 확인 및 의존성 설치
# ============================================================
echo -e "${GREEN}[1/5] Python 환경 설정${NC}"

if [ ! -d "$BACKEND_DIR/venv" ]; then
    echo "  가상 환경 생성 중..."
    python -m venv "$BACKEND_DIR/venv"
fi

# 가상 환경 활성화 (OS에 따라 분기)
if [ -f "$BACKEND_DIR/venv/Scripts/activate" ]; then
    source "$BACKEND_DIR/venv/Scripts/activate"
elif [ -f "$BACKEND_DIR/venv/bin/activate" ]; then
    source "$BACKEND_DIR/venv/bin/activate"
fi

echo "  의존성 설치 중..."
pip install -r "$BACKEND_DIR/requirements.txt" --quiet
echo -e "${GREEN}  Python 환경 설정 완료${NC}"
echo ""

# ============================================================
# 2단계: Docker 컨테이너 기동
# ============================================================
if [ "$SKIP_DOCKER" = false ]; then
    echo -e "${GREEN}[2/5] Docker 컨테이너 기동${NC}"
    cd "$PROJECT_DIR"

    if [ "$RESET" = true ]; then
        echo -e "${YELLOW}  기존 컨테이너 및 볼륨 정리 중...${NC}"
        docker compose --profile core --profile search down -v 2>/dev/null || true
    fi

    echo "  core + search 프로필 기동 중..."
    docker compose --profile core --profile search up -d

    echo "  컨테이너 헬스체크 대기 중..."
    sleep 5
    echo -e "${GREEN}  Docker 컨테이너 기동 완료${NC}"
else
    echo -e "${YELLOW}[2/5] Docker 건너뛰기 (--skip-docker)${NC}"
fi
echo ""

# ============================================================
# 3단계: DB 초기화 (마이그레이션)
# ============================================================
echo -e "${GREEN}[3/5] 데이터베이스 초기화${NC}"
cd "$BACKEND_DIR"

if [ "$SKIP_DOCKER" = false ]; then
    bash "$SCRIPT_DIR/init_db.sh"
else
    echo "  마이그레이션 실행 중..."
    python manage.py migrate --no-input
    echo -e "${GREEN}  마이그레이션 완료${NC}"
fi
echo ""

# ============================================================
# 4단계: 시드 데이터 로드
# ============================================================
echo -e "${GREEN}[4/5] 시드 데이터 로드${NC}"
cd "$BACKEND_DIR"
python manage.py seed_data
echo -e "${GREEN}  시드 데이터 로드 완료${NC}"
echo ""

# ============================================================
# 5단계: 시스템 검증
# ============================================================
echo -e "${GREEN}[5/5] 시스템 검증${NC}"
cd "$BACKEND_DIR"

echo "  Django 시스템 체크 중..."
python manage.py check --no-color
echo -e "${GREEN}  시스템 체크 통과${NC}"

if [ "$SKIP_DOCKER" = false ]; then
    echo "  Elasticsearch 상태 확인 중..."
    python manage.py es_index status 2>/dev/null || echo -e "${YELLOW}  ES 인덱스 미생성 (init_es.sh로 별도 생성 필요)${NC}"
fi

echo ""
echo -e "${BLUE}============================================${NC}"
echo -e "${BLUE} 초기화 완료!${NC}"
echo -e "${BLUE}============================================${NC}"
echo ""
echo "다음 단계:"
echo "  1. 서버 실행: python manage.py runserver"
echo "  2. ES 초기화: bash scripts/init_es.sh"
echo "  3. 테스트 실행: python manage.py test"
echo ""
