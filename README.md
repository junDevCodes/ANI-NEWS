# ANI News Intelligence

SSAFY 2학기 1차 프로젝트 - AI 기반 뉴스 인텔리전스 플랫폼

## 기술 스택

| 영역 | 기술 |
|------|------|
| **프론트엔드** | Vue 3.5 + TypeScript 5 + Vite 6 + Pinia + Tailwind CSS 3 |
| **백엔드** | Django 5.2 + DRF 3.15 + SimpleJWT 5.4 |
| **데이터베이스** | PostgreSQL 16 + pgvector |
| **검색엔진** | Elasticsearch 8.17 (nori 한국어 분석기) |
| **캐시** | Redis 7.2 |
| **스트리밍** | Apache Kafka |
| **배치 처리** | Apache Airflow 2.8 + Spark 3.4 + HDFS |

## 프로젝트 구조

```
project-root/
├── docker-compose.yml          # 통합 Docker Compose (profile 기반)
├── .env / .env.example         # Docker 공통 환경변수
├── docker/                     # Docker 초기화 파일
│   ├── postgres/init.sql       #   pgvector + pg_trgm 확장
│   ├── airflow/Dockerfile      #   Airflow + Java 17 + Spark 3.4
│   └── elasticsearch/          #   nori 분석기 + news 인덱스 매핑
│       └── init-index.sh
├── backend/                    # Django 백엔드
│   ├── config/settings/        #   base.py + development.py
│   ├── accounts/               #   인증 (JWT)
│   ├── articles/               #   뉴스 기사
│   ├── chat/                   #   AI 챗봇
│   ├── market/                 #   시장 정보
│   ├── dashboard/              #   대시보드
│   └── common/                 #   공통 유틸
├── frontend/                   # Vue 3 프론트엔드
├── data/                       # 데이터 분석, Jupyter 노트북
└── docs/                       # 프로젝트 문서
```

## 시작하기

### 사전 요구사항

- Docker Desktop (8GB 이상 메모리 권장)
- Python 3.10+
- Node.js 20+

### 1. 환경변수 설정

```bash
# 루트 환경변수 (Docker Compose용)
cp .env.example .env

# 백엔드 환경변수 (Django용)
cp backend/.env.example backend/.env
```

### 2. 인프라 실행 (Docker Compose)

프로젝트는 **profile 기반** Docker Compose로 필요한 서비스만 선택적으로 실행합니다.

```bash
# Phase 1: 웹 개발 (PostgreSQL + Redis + Elasticsearch + Kibana)
docker compose --profile core --profile search up -d

# Phase 2: + 실시간 파이프라인 (Kafka + Zookeeper)
docker compose --profile core --profile search --profile pipeline up -d

# Phase 3: + 배치 처리 (HDFS + Airflow)
docker compose --profile core --profile search --profile pipeline --profile batch up -d
```

**최초 1회 초기화** (ES 인덱스 생성 + Airflow DB 마이그레이션):

```bash
docker compose --profile core --profile search --profile init up
```

**전체 중단**:

```bash
docker compose --profile core --profile search --profile pipeline --profile batch down
```

#### Docker Compose Profiles

| Profile | 서비스 | 포트 | 용도 |
|---------|--------|------|------|
| `core` | PostgreSQL, Redis | 5432, 6379 | DB + 캐시 |
| `search` | Elasticsearch, Kibana | 9200, 5601 | 검색 + 시각화 |
| `pipeline` | Zookeeper, Kafka | 2181, 9092 | 실시간 스트리밍 |
| `batch` | HDFS, Airflow (webserver, scheduler, worker) | 9870, 8080 | 배치 처리 |
| `init` | airflow-init, es-init | - | 1회성 초기화 |

### 3. 백엔드 실행

```bash
cd backend
python -m venv venv && . venv/Scripts/activate  # Windows Git Bash
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver 8000
```

### 4. 프론트엔드 실행

```bash
cd frontend
npm install
npm run dev
```

## 서비스 접속 URL

| 서비스 | URL | 비고 |
|--------|-----|------|
| Django API | http://localhost:8000 | Swagger: `/api/v1/docs/` |
| Vue 프론트엔드 | http://localhost:5173 | Vite dev server |
| Kibana | http://localhost:5601 | ES 시각화 |
| Airflow | http://localhost:8080 | 배치 워크플로우 |
| HDFS NameNode | http://localhost:9870 | 파일 시스템 UI |

## 문서

- [프로젝트 개요](docs/01_PROJECT_OVERVIEW.md)
- [데이터베이스 ERD](docs/03_DATABASE_ERD.md)
- [코드 컨벤션](docs/CODE_CONVENTION.md)
- [Git 컨벤션](docs/GIT_CONVENTION.md)
- [브랜치 전략](docs/BRANCH_STRATEGY.md)
