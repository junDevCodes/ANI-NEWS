# ANI News Intelligence - 설치 및 실행 가이드

> **최종 갱신일**: 2026-02-06

---

## 사전 요구사항

- Python 3.11+
- Node.js 18+
- Docker Desktop (PostgreSQL, Redis, Elasticsearch 용)
- Git

---

## 1. 저장소 클론

```bash
git clone <repository-url>
cd SSAFY_2nd_Semester_1_PJT
```

---

## 2. 백엔드 설정

### 2-1. 가상환경 생성 및 패키지 설치

```bash
cd backend
python -m venv venv

# Windows (Git Bash)
. venv/Scripts/activate

# Linux/Mac
source venv/bin/activate

pip install -r requirements.txt
```

### 2-2. Docker 서비스 실행

```bash
# PostgreSQL + pgvector
docker compose --profile core up -d

# (선택) Elasticsearch
docker compose --profile search up -d

# (선택) Redis
docker compose --profile cache up -d
```

### 2-3. 데이터베이스 초기화

```bash
# 마이그레이션 실행
python manage.py migrate

# 시드 데이터 로드
python manage.py seed_data

# 또는 데모 데이터 생성 (더 풍부한 데이터)
python manage.py setup_demo
```

### 2-4. 서버 실행

```bash
python manage.py runserver 8000
```

### 2-5. 테스트 실행

```bash
# SQLite in-memory 테스트 (Docker 불필요)
DJANGO_SETTINGS_MODULE=config.settings.testing python manage.py test -v 2
```

---

## 3. 프론트엔드 설정

### 3-1. 패키지 설치

```bash
cd frontend
npm install
```

### 3-2. 환경 변수 설정

```bash
# .env.development (기본값으로 동작)
VITE_API_BASE_URL=http://localhost:8000
```

### 3-3. 개발 서버 실행

```bash
npm run dev
```

### 3-4. 타입 체크 및 빌드

```bash
# TypeScript 타입 체크
npm run type-check

# 프로덕션 빌드
npm run build
```

---

## 4. 데이터 파이프라인 (선택)

### 4-1. 패키지 설치

```bash
cd data-pipeline
pip install -r requirements.txt
```

### 4-2. 테스트 실행

```bash
python -m pytest -v
```

---

## 5. 주요 엔드포인트

| URL | 설명 |
|---|---|
| `http://localhost:8000/api/v1/articles/` | 기사 목록 |
| `http://localhost:8000/api/v1/auth/login` | 로그인 |
| `http://localhost:8000/api/v1/market/indices` | 시장 지수 |
| `http://localhost:8000/api/v1/market/trending` | 트렌딩 종목 |
| `http://localhost:8000/api/v1/dashboard/` | 대시보드 |
| `http://localhost:8000/api/v1/chat/sessions` | 채팅 세션 |
| `http://localhost:8000/api/schema/swagger/` | Swagger UI |
| `http://localhost:5173` | 프론트엔드 |

---

## 6. 트러블슈팅

### 포트 충돌
```bash
# 8000번 포트 사용 중인 경우
python manage.py runserver 8001
# .env.development의 VITE_API_BASE_URL도 변경
```

### Docker 컨테이너 미실행
```bash
# 컨테이너 상태 확인
docker compose ps

# 로그 확인
docker compose logs -f postgres
```

### 마이그레이션 오류
```bash
# 마이그레이션 초기화 (개발 환경만)
python manage.py migrate --run-syncdb
```
