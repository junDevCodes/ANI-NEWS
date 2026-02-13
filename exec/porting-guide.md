# ANI News Intelligence - 포팅 가이드

> 이 문서는 ANI News Intelligence 프로젝트를 로컬 개발 환경 또는 EC2 프로덕션 환경에 처음부터 배포하기 위한 가이드입니다.

---

## 목차

1. [프로젝트 개요](#1-프로젝트-개요)
2. [시스템 아키텍처](#2-시스템-아키텍처)
3. [사전 요구사항](#3-사전-요구사항)
4. [소스 코드 준비](#4-소스-코드-준비)
5. [환경 변수 설정](#5-환경-변수-설정)
6. [로컬 개발 환경 구축](#6-로컬-개발-환경-구축)
7. [EC2 프로덕션 배포](#7-ec2-프로덕션-배포)
8. [데이터 파이프라인 구축](#8-데이터-파이프라인-구축)
9. [데이터 적재 및 리포트 생성](#9-데이터-적재-및-리포트-생성)
10. [검증 및 헬스체크](#10-검증-및-헬스체크)
11. [서비스별 접속 정보](#11-서비스별-접속-정보)
12. [트러블슈팅](#12-트러블슈팅)

---

## 1. 프로젝트 개요

### 1.1 프로젝트 소개

ANI(AI News Intelligence)는 뉴스 기사를 실시간으로 수집, 분석, 큐레이션하는 풀스택 뉴스 인텔리전스 플랫폼입니다.

### 1.2 주요 기능

| 기능 | 설명 |
|------|------|
| 뉴스 수집 | Google News RSS + 본문 크롤링 → Kafka → PostgreSQL/ES/HDFS |
| AI 챗봇 | Gemini 기반 뉴스 질의응답 (RAG + 벡터 검색) |
| 벡터 검색 | pgvector + Elasticsearch dense_vector 기반 시맨틱 검색 |
| 관리자 대시보드 | 일간/주간/월간 리포트 (Spark/Python 분석) |
| 사용자 맞춤 추천 | 카테고리 가중치 기반 개인화 피드 |
| Google OAuth2 | 소셜 로그인 + JWT 인증 |

### 1.3 기술 스택

| 계층 | 기술 |
|------|------|
| Frontend | Vue 3 + TypeScript + Vite + Tailwind CSS + pnpm |
| Backend | Django 5.2 + DRF + SimpleJWT |
| Database | PostgreSQL 16 (pgvector) |
| Cache | Redis 7.2 |
| Search | Elasticsearch 8.17 (Nori 한국어 분석기) |
| Message Queue | Apache Kafka 7.7 (KRaft 모드) |
| Batch | Apache Spark 3.5.3 + Apache Airflow 2.10.4 |
| Storage | HDFS (Hadoop 3.2.1) |
| Proxy | Nginx (SSL/TLS, Let's Encrypt) |
| Monitoring | Prometheus + Grafana |
| CI/CD | Jenkins |
| Container | Docker + Docker Compose |

---

## 2. 시스템 아키텍처

```
┌──────────────────────────────────────────────────────────────┐
│                         클라이언트                             │
│                    http://localhost (개발)                     │
│                    https://domain.com (운영)                   │
└──────────────────────┬───────────────────────────────────────┘
                       │
                ┌──────▼──────┐
                │    Nginx    │ :80 (개발) / :80+443 (운영)
                │  (리버스    │
                │   프록시)   │
                └──┬──────┬──┘
          /        │      │  /api/
   ┌───────────────▼┐  ┌──▼────────────────┐
   │   Frontend     │  │    Backend        │
   │   Vue 3        │  │    Django 5.2     │
   │   :5173 (dev)  │  │    :8000          │
   │   :80 (prod)   │  │    DRF + JWT      │
   └────────────────┘  └──┬──────┬────┬────┘
                          │      │    │
              ┌───────────▼┐  ┌──▼──┐ │
              │ PostgreSQL  │  │Redis│ │
              │ + pgvector  │  │:6379│ │
              │ :5432       │  └─────┘ │
              └─────────────┘     ┌────▼────────────┐
                                  │ Elasticsearch   │
                                  │ + Nori          │
                                  │ :9200           │
                                  └─────────────────┘

┌──────────────────────────────────────────────────────────────┐
│                     데이터 파이프라인                          │
│                                                              │
│  RSS Feed ──► Producer ──► Kafka ──► Consumer ──┬► PostgreSQL│
│                            :9092                ├► ES        │
│                                                 └► HDFS     │
│                                                              │
│  Airflow (Scheduler + Worker)                                │
│  ├─ daily_report_dag (매일 01:00)                            │
│  ├─ report_missing_scan_dag (매일 02:30)                     │
│  ├─ news_collection_dag (주기적 수집)                         │
│  └─ report_generate_dag (수동/트리거)                         │
│                                                              │
│  HDFS NameNode :9870 + DataNode :9864                        │
│  Spark 3.5.3 (Airflow Worker 내장)                           │
└──────────────────────────────────────────────────────────────┘
```

### 2.1 Docker Compose 프로필 구조

| 프로필 | 서비스 | 용도 |
|--------|--------|------|
| `core` | nginx, postgres, redis, backend, frontend, elasticsearch, es-init | 핵심 웹 애플리케이션 |
| `pipeline` | kafka, schema-registry, kafka-init, hdfs-namenode, hdfs-datanode, hdfs-init, airflow-*, kibana | 데이터 수집/배치 파이프라인 |
| `monitoring` | prometheus, grafana, node-exporter | 모니터링 |
| `cicd` | jenkins | CI/CD |

---

## 3. 사전 요구사항

### 3.1 필수 소프트웨어

| 소프트웨어 | 최소 버전 | 확인 명령어 |
|-----------|----------|------------|
| Docker | 24.0+ | `docker --version` |
| Docker Compose | v2.20+ | `docker compose version` |
| Git | 2.30+ | `git --version` |

### 3.2 권장 시스템 사양

| 항목 | 로컬 개발 (core만) | 전체 (core + pipeline) |
|------|-------------------|----------------------|
| CPU | 4코어 이상 | 8코어 이상 |
| RAM | 8GB 이상 | 16GB 이상 |
| Disk | 20GB 이상 | 50GB 이상 |
| OS | Windows 10+, macOS, Linux | Ubuntu 22.04 LTS 권장 |

### 3.3 필요 포트

아래 포트가 사용 중이 아닌지 확인하세요.

| 포트 | 서비스 | 프로필 |
|------|--------|--------|
| 80 | Nginx | core |
| 443 | Nginx (SSL, 운영) | core |
| 5173 | Frontend (Vite dev) | core |
| 8000 | Backend (Django) | core |
| 5432 | PostgreSQL | core |
| 6379 | Redis | core |
| 9200 | Elasticsearch | core |
| 9092 | Kafka | pipeline |
| 8081 | Schema Registry | pipeline |
| 9870 | HDFS NameNode | pipeline |
| 8181 | Airflow WebServer | pipeline |
| 5601 | Kibana | pipeline |
| 9090 | Prometheus | monitoring |
| 3000 | Grafana | monitoring |
| 8080 | Jenkins | cicd |

---

## 4. 소스 코드 준비

### 4.1 리포지토리 클론

```bash
git clone https://github.com/SSAFY-2nd-Semester-1-2-PJT/SSAFY_2nd_Semester_1_PJT.git
cd SSAFY_2nd_Semester_1_PJT
```

### 4.2 디렉토리 구조

```
SSAFY_2nd_Semester_1_PJT/
├── backend/                    # Django REST API
│   ├── accounts/               # 사용자 인증/계정
│   ├── articles/               # 뉴스 기사 CRUD
│   ├── chat/                   # AI 챗봇 (Gemini)
│   ├── common/                 # 공통 유틸리티
│   ├── dashboard/              # 관리자 대시보드/리포트
│   ├── market/                 # 시장 정보
│   ├── config/                 # Django 설정
│   │   └── settings/
│   │       ├── base.py         # 공통 설정
│   │       ├── development.py  # 개발 환경
│   │       └── production.py   # 운영 환경
│   ├── requirements.txt
│   └── manage.py
├── frontend/                   # Vue 3 + Vite
│   ├── src/
│   ├── package.json
│   └── pnpm-lock.yaml
├── data-pipeline/              # 데이터 파이프라인
│   ├── producer/               # Kafka Producer (RSS, Dataset)
│   ├── consumer/               # Kafka Consumer → PG/ES/HDFS
│   ├── batch/                  # Spark 배치 처리
│   ├── dags/                   # Airflow DAG 정의
│   ├── common/                 # 공통 모듈
│   ├── config.py               # 파이프라인 설정
│   └── requirements.txt
├── docker/                     # Docker 설정 파일
│   ├── backend/Dockerfile
│   ├── frontend/Dockerfile
│   ├── airflow/Dockerfile
│   ├── elasticsearch/
│   │   ├── Dockerfile
│   │   └── init-index.sh       # ES 인덱스 초기화
│   ├── kafka/
│   │   └── init-topics.sh      # Kafka 토픽 생성
│   ├── nginx/
│   │   ├── nginx.dev.conf
│   │   └── nginx.prod.conf
│   ├── postgres/
│   │   └── init.sql            # pgvector, pg_trgm 확장 활성화
│   ├── prometheus/
│   └── grafana/
├── docker-compose.yml          # 기본 (개발 환경)
├── docker-compose.prod.yml     # 프로덕션 오버라이드
├── .env.example                # 환경 변수 템플릿 (루트)
├── .env.prod.example           # 프로덕션 환경 변수 템플릿
└── Jenkinsfile                 # CI/CD 파이프라인
```

---

## 5. 환경 변수 설정

### 5.1 루트 `.env` 파일 생성 (Docker Compose용)

```bash
cp .env.example .env
```

`.env` 파일을 열어 아래 값을 설정합니다:

```env
# ============================================================
# 공통
# ============================================================
COMPOSE_PROJECT_NAME=ani-news

# ============================================================
# PostgreSQL
# ============================================================
POSTGRES_DB=custom_news
POSTGRES_USER=ssafy
POSTGRES_PASSWORD=ssafy

# ============================================================
# Chatbot (Gemini)
# - Google AI Studio에서 API 키 발급: https://aistudio.google.com/
# ============================================================
GEMINI_API_KEY=<your-gemini-api-key>
GEMINI_MODEL=gemini-2.5-flash
LLM_TIMEOUT_SECONDS=20

# ============================================================
# Embedding (GMS OpenAI-compatible)
# - SSAFY GMS 또는 OpenAI API 키 사용
# ============================================================
GMS_KEY=<your-gms-key>
GMS_OPENAI_BASE_URL=https://gms.ssafy.io/gmsapi/api.openai.com/v1
GMS_EMBEDDING_MODEL=text-embedding-3-small
GMS_EMBEDDING_DIMENSIONS=1536

# ============================================================
# Google OAuth2
# - Google Cloud Console에서 OAuth 2.0 클라이언트 ID 생성
# - 승인된 리디렉션 URI: http://localhost/login/callback
# ============================================================
GOOGLE_CLIENT_ID=<your-google-client-id>.apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=<your-google-client-secret>
GOOGLE_ADMIN_EMAILS=admin@example.com
VITE_GOOGLE_CLIENT_ID=<your-google-client-id>.apps.googleusercontent.com

# ============================================================
# 이메일 SMTP (선택 - 비밀번호 재설정용)
# - 개발 환경에서는 콘솔 출력으로 대체 가능
# ============================================================
EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_HOST_USER=<your-email@gmail.com>
EMAIL_HOST_PASSWORD=<your-app-password>
DEFAULT_FROM_EMAIL=noreply@aninews.kr
PASSWORD_HISTORY_COUNT=5

# ============================================================
# Elasticsearch
# ============================================================
ES_JAVA_OPTS=-Xms512m -Xmx512m

# ============================================================
# Airflow
# - Fernet Key 생성: python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
# ============================================================
AIRFLOW_FERNET_KEY=<your-fernet-key>
AIRFLOW_API_URL=http://airflow-webserver:8080
AIRFLOW_API_USERNAME=admin
AIRFLOW_API_PASSWORD=admin

# ============================================================
# HDFS
# ============================================================
HDFS_CLUSTER_NAME=hadoop-cluster

# ============================================================
# 모니터링
# ============================================================
GRAFANA_PASSWORD=admin
METRICS_ENABLED=false
```

### 5.2 Airflow Fernet Key 생성 방법

Fernet Key는 Airflow가 비밀번호를 암호화할 때 사용합니다. 아래 명령어로 생성합니다:

```bash
# 방법 1: Python 사용
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"

# 방법 2: cryptography 패키지가 없을 때
pip install cryptography && python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

출력된 값을 `.env`의 `AIRFLOW_FERNET_KEY`에 붙여넣습니다.

### 5.3 API 키 발급 안내

| 서비스 | 발급 URL | 비고 |
|--------|----------|------|
| Gemini API | https://aistudio.google.com/ | 챗봇 기능용 (무료 tier 가능) |
| Google OAuth2 | https://console.cloud.google.com/apis/credentials | 소셜 로그인용 |
| GMS Embedding | SSAFY 내부 서비스 | 벡터 임베딩용 |

> **참고**: Gemini API Key와 Google OAuth2가 없어도 기본 뉴스 조회/검색 기능은 정상 동작합니다. 챗봇과 소셜 로그인만 비활성화됩니다.

---

## 6. 로컬 개발 환경 구축

### 6.1 Core 서비스만 실행 (최소 구성)

뉴스 조회, API, 프론트엔드만 필요한 경우:

```bash
# 1. 이미지 빌드 및 컨테이너 시작
docker compose --profile core up --build -d

# 2. 시작 확인 (모든 서비스가 healthy가 될 때까지 대기)
docker compose --profile core ps
```

**시작 순서** (자동 처리됨):
1. `postgres` (healthcheck 통과 대기)
2. `redis` (healthcheck 통과 대기)
3. `elasticsearch` (healthcheck 통과 대기)
4. `es-init` (ES 인덱스 생성)
5. `backend` (Django migrate + runserver)
6. `frontend` (Vite dev server)
7. `nginx` (리버스 프록시)

### 6.2 Django 마이그레이션 확인

backend 컨테이너가 시작되면 자동으로 마이그레이션이 실행되지만, 수동 확인이 필요한 경우:

```bash
# 마이그레이션 상태 확인
docker exec ani-backend python manage.py showmigrations

# 수동 마이그레이션 실행
docker exec ani-backend python manage.py migrate
```

### 6.3 슈퍼유저 생성 (Django Admin 접속용)

```bash
docker exec -it ani-backend python manage.py createsuperuser
```

이메일, 비밀번호를 입력하면 Django Admin(`http://localhost/admin/`)에 접속할 수 있습니다.

### 6.4 접속 확인

| 서비스 | URL | 설명 |
|--------|-----|------|
| 프론트엔드 | http://localhost | 메인 웹 페이지 |
| API 문서 (Swagger) | http://localhost/api/v1/schema/swagger-ui/ | API 명세 |
| Django Admin | http://localhost/api/v1/admin/ | DB 관리 |
| 헬스체크 | http://localhost/api/v1/health/ready/ | 서비스 상태 확인 |

### 6.5 전체 서비스 실행 (Core + Pipeline)

데이터 수집/배치 파이프라인까지 필요한 경우:

```bash
# Core + Pipeline 모두 시작
docker compose --profile core --profile pipeline up --build -d
```

**추가 시작되는 서비스:**
- Kafka (KRaft 모드, 토픽 자동 생성)
- HDFS (NameNode + DataNode, 디렉토리 자동 생성)
- Airflow (WebServer + Scheduler + Worker)
- Schema Registry
- Kibana

### 6.6 모니터링 추가 (선택)

```bash
docker compose --profile core --profile pipeline --profile monitoring up --build -d
```

### 6.7 서비스 중지

```bash
# 전체 중지 (데이터 보존)
docker compose --profile core --profile pipeline down

# 전체 중지 + 볼륨 삭제 (주의: 모든 데이터 삭제)
docker compose --profile core --profile pipeline down -v
```

---

## 7. EC2 프로덕션 배포

### 7.1 EC2 인스턴스 요구사항

| 항목 | 권장 |
|------|------|
| 인스턴스 타입 | t3.xlarge (4vCPU, 16GB) 이상 |
| OS | Ubuntu 22.04 LTS |
| 디스크 | 50GB SSD 이상 |
| 보안 그룹 | 80, 443, 22(SSH) 인바운드 허용 |

### 7.2 EC2 초기 설정

```bash
# 1. 시스템 업데이트
sudo apt update && sudo apt upgrade -y

# 2. Docker 설치
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker $USER

# 3. Docker Compose 플러그인 확인 (Docker 24+ 에 포함)
docker compose version

# 4. 재로그인 (docker 그룹 반영)
exit
# SSH 재접속 후 docker ps 로 확인
```

### 7.3 소스 코드 배포

```bash
cd ~
git clone https://github.com/SSAFY-2nd-Semester-1-2-PJT/SSAFY_2nd_Semester_1_PJT.git
cd SSAFY_2nd_Semester_1_PJT
```

### 7.4 프로덕션 환경 변수 설정

```bash
cp .env.prod.example .env
```

`.env` 파일을 편집하여 프로덕션 값을 설정합니다:

```bash
nano .env
```

**반드시 변경해야 하는 값:**

```env
# Django 보안
DJANGO_SECRET_KEY=<랜덤-50자-이상-문자열>
DJANGO_ALLOWED_HOSTS=your-domain.com
DJANGO_CORS_ALLOWED_ORIGINS=https://your-domain.com
DJANGO_CSRF_TRUSTED_ORIGINS=https://your-domain.com

# PostgreSQL (운영용 비밀번호)
POSTGRES_PASSWORD=<강력한-비밀번호>

# Airflow Fernet Key
AIRFLOW_FERNET_KEY=<생성된-fernet-key>

# API 키들
GEMINI_API_KEY=<실제-키>
GMS_KEY=<실제-키>
GOOGLE_CLIENT_ID=<실제-클라이언트-ID>
GOOGLE_CLIENT_SECRET=<실제-시크릿>
```

### 7.5 SSL 인증서 발급 (Let's Encrypt)

```bash
# 1. certbot 설치
sudo apt install certbot -y

# 2. 인증서 발급 (standalone 모드, 80 포트 사용)
sudo certbot certonly --standalone -d your-domain.com --email admin@your-domain.com --agree-tos --no-eff-email

# 3. 인증서 위치 확인
sudo ls /etc/letsencrypt/live/your-domain.com/
# fullchain.pem, privkey.pem 파일이 존재해야 합니다
```

> **참고**: `nginx.prod.conf`의 `server_name`과 `ssl_certificate` 경로를 실제 도메인에 맞게 수정해야 합니다.

### 7.6 nginx 설정 수정

```bash
# docker/nginx/nginx.prod.conf 에서 도메인 변경
sed -i 's/i14m104.p.ssafy.io/your-domain.com/g' docker/nginx/nginx.prod.conf
```

### 7.7 프로덕션 컨테이너 시작

```bash
# Core 서비스
docker compose -f docker-compose.yml -f docker-compose.prod.yml \
  --profile core up --build -d

# Pipeline 추가
docker compose -f docker-compose.yml -f docker-compose.prod.yml \
  --profile core --profile pipeline up --build -d

# 모니터링 추가
docker compose -f docker-compose.yml -f docker-compose.prod.yml \
  --profile core --profile pipeline --profile monitoring up --build -d
```

### 7.8 프로덕션과 개발 환경의 차이

| 항목 | 개발 | 프로덕션 |
|------|------|---------|
| Frontend | Vite dev server (HMR) | nginx 정적 파일 서빙 |
| Backend | `runserver` | gunicorn (4 workers) |
| Django | DEBUG=True | DEBUG=False |
| Nginx | HTTP only (port 80) | HTTPS (443) + HTTP→HTTPS 리다이렉트 |
| 재시작 정책 | `no` | `unless-stopped` |
| 로그 | 무제한 | json-file (50MB * 5 로테이션) |
| CORS | 전체 허용 | 지정된 도메인만 |

---

## 8. 데이터 파이프라인 구축

### 8.1 파이프라인 아키텍처

```
데이터 소스                Kafka              Consumer            저장소
─────────              ─────              ────────            ──────
Google News RSS ──┐                    ┌─► PostgreSQL (기사 테이블)
                  ├──► news 토픽 ──────┼─► Elasticsearch (검색 인덱스)
Dataset CSV ──────┘    (3 파티션)       └─► HDFS (원본 보관)
```

### 8.2 Kafka 토픽 구조

Pipeline 프로필 시작 시 `kafka-init` 컨테이너가 자동으로 생성합니다.

| 토픽 | 파티션 | 용도 |
|------|--------|------|
| `news` | 3 | 메인 뉴스 기사 (카테고리 기반 파티셔닝) |
| `news.dlq` | 1 | Dead Letter Queue (처리 실패 메시지) |
| `news.enriched` | 3 | 임베딩/메타데이터 보강된 기사 |
| `news.quality-alerts` | 1 | 데이터 품질 알림 |

### 8.3 HDFS 디렉토리 구조

Pipeline 시작 시 `hdfs-init` 컨테이너가 자동으로 생성합니다.

```
/user/news/
├── realtime/    # 실시간 수집된 기사 JSON
├── backup/      # 백업
├── bronze/      # Raw 데이터 (메달리온 아키텍처)
├── silver/      # 정제된 데이터
└── gold/        # 분석 결과
```

### 8.4 Elasticsearch 인덱스

Core 프로필 시작 시 `es-init` 컨테이너가 자동으로 생성합니다.

**인덱스명**: `news`

| 필드 | 타입 | 분석기 |
|------|------|--------|
| title | text | korean (Nori) |
| summary | text | korean (Nori) |
| content | text | korean (Nori) |
| keywords | keyword | - |
| category_name | keyword | - |
| source_name | keyword | - |
| write_date | date | - |
| embedding | dense_vector (1536차원) | cosine 유사도 |
| view_count | integer | - |
| like_count | integer | - |

### 8.5 Airflow DAG 스케줄

| DAG | 스케줄 | 역할 |
|-----|--------|------|
| `daily_report_dag` | 매일 01:00 KST | 전일 일간 리포트 생성 |
| `report_missing_scan_dag` | 매일 02:30 KST | 누락 리포트 탐지 → 자동 트리거 |
| `report_generate_dag` | 수동/트리거 | 특정 기간 리포트 생성 |
| `news_collection_dag` | 수동/주기 | RSS 뉴스 수집 |

### 8.6 Airflow 웹 UI 초기 설정

```bash
# Airflow 관리자 계정 생성
docker exec ani-airflow-webserver airflow users create \
  --username admin \
  --password admin \
  --firstname Admin \
  --lastname User \
  --role Admin \
  --email admin@example.com
```

Airflow 웹 UI(`http://localhost:8181`)에 접속하여 필요한 DAG를 Unpause(활성화)합니다.

---

## 9. 데이터 적재 및 리포트 생성

### 9.1 실시간 뉴스 수집 (RSS)

Pipeline 프로필이 실행 중인 상태에서 Airflow의 `news_collection_dag`를 활성화하면 자동으로 Google News RSS에서 기사를 수집합니다.

수동 수집:
```bash
docker exec ani-airflow-worker bash -c "
cd /opt/airflow/data-pipeline
python producer/rss_producer.py
"
```

### 9.2 대량 데이터 적재 (CSV Dataset)

CSV 데이터셋이 있는 경우:

```bash
# 1. CSV 파일을 EC2로 업로드
scp -i your-key.pem dataset.csv ubuntu@ec2-ip:~/dataset.csv

# 2. Airflow Worker에서 실행
docker exec ani-airflow-worker bash -c "
cd /opt/airflow/data-pipeline
python producer/dataset_loader.py /home/ubuntu/dataset.csv \
  --max-age-days 90 \
  --crawl-images
"
```

| 옵션 | 설명 |
|------|------|
| `--max-age-days 90` | 최근 90일 이내 기사만 적재 |
| `--crawl-images` | 기사 링크에서 이미지 URL 크롤링 (느림) |
| `--end-date 2025-12-14` | 해당 날짜 이전 기사만 적재 |

### 9.3 PG → ES 동기화

PostgreSQL의 기사를 Elasticsearch에 동기화합니다:

```bash
# 전체 동기화 (최초 1회)
docker exec ani-backend python manage.py sync_elasticsearch --full --batch-size 200

# 특정 날짜 이후 증분 동기화
docker exec ani-backend python manage.py sync_elasticsearch --since 2026-02-01

# ES에만 있는 고아 문서 정리
docker exec ani-backend python manage.py sync_elasticsearch --delete-orphans

# dry-run (실행 없이 대상 건수만 확인)
docker exec ani-backend python manage.py sync_elasticsearch --full --dry-run
```

### 9.4 일간/주간/월간 리포트 생성

#### 9.4.1 리포트 구조

```
DailyReportSnapshot (일일)  →  mynews_daily_report_snapshot 테이블
    ↓ 롤업 (합산)
PeriodicReportSnapshot (주간/월간/연간)  →  mynews_period_report_snapshot 테이블
```

#### 9.4.2 일간 리포트 백필

```bash
docker exec -it ani-airflow-worker bash
cd /opt/airflow/data-pipeline

# dry-run으로 먼저 테스트
python batch/spark_daily_report.py --date 2026-02-12 --period daily --use-db --dry-run

# 실제 실행 (1일치)
python batch/spark_daily_report.py --date 2026-02-12 --period daily --use-db
```

#### 9.4.3 전체 백필 스크립트

`backfill.sh` 파일을 생성하여 실행합니다:

```bash
#!/bin/bash
cd /opt/airflow/data-pipeline

echo "===== [1/3] 일간 리포트 백필 ====="
DATES=$(python -c "import psycopg2,os;conn=psycopg2.connect(host=os.environ.get('DB_HOST','postgres'),port=5432,database='custom_news',user='ssafy',password='ssafy');cur=conn.cursor();cur.execute('SELECT DISTINCT write_date::date FROM mynews_article WHERE deleted_at IS NULL ORDER BY 1');[print(r[0]) for r in cur.fetchall()];conn.close()")
for d in $DATES; do
  echo "=== 일일 리포트: $d ==="
  python batch/spark_daily_report.py --date "$d" --period daily --use-db
done

echo "===== [2/3] 주간 리포트 생성 ====="
for d in 2025-12-15 2025-12-22 2025-12-29 2026-01-05 2026-01-12 2026-01-19 2026-01-26 2026-02-02 2026-02-09; do
  echo "=== 주간 리포트: $d ==="
  python batch/spark_daily_report.py --date "$d" --period week --use-db
done

echo "===== [3/3] 월간 리포트 생성 ====="
python batch/spark_daily_report.py --date 2025-12-15 --period month --use-db
python batch/spark_daily_report.py --date 2026-01-15 --period month --use-db
python batch/spark_daily_report.py --date 2026-02-15 --period month --use-db

echo "===== 전체 백필 완료 ====="
```

실행:
```bash
# 스크립트를 컨테이너에 복사
docker cp backfill.sh ani-airflow-worker:/tmp/backfill.sh

# 백그라운드 실행
docker exec ani-airflow-worker bash -c "nohup bash /tmp/backfill.sh > /tmp/report_backfill.log 2>&1 &"

# 로그 확인
docker exec ani-airflow-worker tail -f /tmp/report_backfill.log
```

#### 9.4.4 리포트 CLI 옵션

| 옵션 | 설명 |
|------|------|
| `--date YYYY-MM-DD` | 분석 대상 날짜 (미지정 시 어제) |
| `--period daily\|week\|month\|year` | 리포트 기간 타입 |
| `--use-db` | PostgreSQL에서 기사 조회 |
| `--use-spark` | Spark 분석 엔진 사용 (미지정 시 Python) |
| `--dry-run` | 저장 없이 결과만 출력 |
| `--output-dir ./reports` | JSON 파일도 추가 저장 |

---

## 10. 검증 및 헬스체크

### 10.1 서비스 상태 확인

```bash
# 전체 컨테이너 상태
docker compose --profile core --profile pipeline ps

# 각 서비스 로그 확인
docker logs ani-backend --tail 50
docker logs ani-frontend --tail 50
docker logs ani-postgres --tail 50
docker logs ani-elasticsearch --tail 50
```

### 10.2 데이터베이스 확인

```bash
# DB 접속
docker exec -it ani-postgres psql -U ssafy -d custom_news

# 기사 수 확인
SELECT COUNT(*) FROM mynews_article WHERE deleted_at IS NULL;

# 카테고리 분포
SELECT c.code, c.name, COUNT(*) AS cnt
FROM mynews_article a
JOIN mynews_category c ON a.category_id = c.id
WHERE a.deleted_at IS NULL
GROUP BY c.code, c.name
ORDER BY cnt DESC;

# 리포트 현황
SELECT 'daily' AS type, COUNT(*) AS cnt FROM mynews_daily_report_snapshot
UNION ALL
SELECT period_type, COUNT(*) FROM mynews_period_report_snapshot GROUP BY period_type;
```

### 10.3 Elasticsearch 확인

```bash
# 문서 수 확인
docker exec ani-backend python -c "from elasticsearch import Elasticsearch; es = Elasticsearch('http://elasticsearch:9200'); print(es.count(index='news'))"

# 인덱스 상태
curl http://localhost:9200/_cat/indices?v
```

### 10.4 API 테스트

```bash
# 헬스체크
curl http://localhost/api/v1/health/ready/

# 기사 목록
curl http://localhost/api/v1/articles/

# 일간 리포트
curl "http://localhost/api/v1/dashboard/admin/daily?date=2026-02-12"

# 주간 리포트
curl "http://localhost/api/v1/dashboard/admin/periodic?period=week&date=2026-02-12"

# 월간 리포트
curl "http://localhost/api/v1/dashboard/admin/periodic?period=month&date=2026-01-15"
```

### 10.5 리포트 건수 확인

```bash
docker exec ani-backend python -c "import django,os;os.environ.setdefault('DJANGO_SETTINGS_MODULE','config.settings.development');django.setup();from dashboard.models import DailyReportSnapshot,PeriodicReportSnapshot;print(f'일일: {DailyReportSnapshot.objects.count()}건');print(f'주간: {PeriodicReportSnapshot.objects.filter(period_type=\"week\").count()}건');print(f'월간: {PeriodicReportSnapshot.objects.filter(period_type=\"month\").count()}건')"
```

---

## 11. 서비스별 접속 정보

### 11.1 개발 환경 (로컬)

| 서비스 | URL | 계정 |
|--------|-----|------|
| 메인 페이지 | http://localhost | - |
| API 문서 | http://localhost/api/v1/schema/swagger-ui/ | - |
| Django Admin | http://localhost/api/v1/admin/ | createsuperuser로 생성 |
| Airflow | http://localhost:8181 | admin / admin |
| Kibana | http://localhost:5601 | - |
| Grafana | http://localhost:3000 | admin / admin |
| Prometheus | http://localhost:9090 | - |
| HDFS WebUI | http://localhost:9870 | - |

### 11.2 프로덕션 환경

| 서비스 | URL |
|--------|-----|
| 메인 페이지 | https://your-domain.com |
| API | https://your-domain.com/api/v1/ |
| Airflow | https://your-domain.com/airflow/ |
| Kibana | https://your-domain.com/kibana/ |
| Grafana | https://your-domain.com/grafana/ |
| Jenkins | https://your-domain.com/jenkins/ |
| Prometheus | https://your-domain.com/prometheus/ |

---

## 12. 트러블슈팅

### 12.1 Docker 이미지 빌드 실패

**증상**: `i14m104.p.ssafy.io:8088` 레지스트리에서 이미지를 pull 할 수 없음

**해결**: SSAFY 내부 레지스트리는 외부에서 접근 불가. `docker-compose.yml`에서 이미지 이름을 공식 이미지로 변경:

```yaml
# 변경 전
image: i14m104.p.ssafy.io:8088/ani-news/python:3.11-slim
# 변경 후
image: python:3.11-slim
```

주요 변경 대상:

| 서비스 | 변경 전 (SSAFY 레지스트리) | 변경 후 (Docker Hub) |
|--------|--------------------------|---------------------|
| postgres | `i14m104.p.ssafy.io:8088/ani-news/pgvector/pgvector:pg16` | `pgvector/pgvector:pg16` |
| redis | `i14m104.p.ssafy.io:8088/ani-news/redis:7.2-alpine` | `redis:7.2-alpine` |
| nginx | `i14m104.p.ssafy.io:8088/ani-news/nginx:alpine` | `nginx:alpine` |
| kafka | `i14m104.p.ssafy.io:8088/ani-news/confluentinc/cp-kafka:7.7.1` | `confluentinc/cp-kafka:7.7.1` |
| elasticsearch | `i14m104.p.ssafy.io:8088/ani-news/docker.elastic.co/elasticsearch/elasticsearch:8.17.0` | `docker.elastic.co/elasticsearch/elasticsearch:8.17.0` |
| airflow | `i14m104.p.ssafy.io:8088/ani-news/apache/airflow:2.10.4-python3.11` | `apache/airflow:2.10.4-python3.11` |
| hdfs-namenode | `i14m104.p.ssafy.io:8088/ani-news/bde2020/hadoop-namenode:2.0.0-hadoop3.2.1-java8` | `bde2020/hadoop-namenode:2.0.0-hadoop3.2.1-java8` |
| hdfs-datanode | `i14m104.p.ssafy.io:8088/ani-news/bde2020/hadoop-datanode:2.0.0-hadoop3.2.1-java8` | `bde2020/hadoop-datanode:2.0.0-hadoop3.2.1-java8` |
| kibana | `i14m104.p.ssafy.io:8088/ani-news/docker.elastic.co/kibana/kibana:8.17.0` | `docker.elastic.co/kibana/kibana:8.17.0` |
| jenkins | `i14m104.p.ssafy.io:8088/ani-news/jenkins/jenkins:lts` | `jenkins/jenkins:lts` |
| grafana | `i14m104.p.ssafy.io:8088/ani-news/grafana/grafana:11.3.0` | `grafana/grafana:11.3.0` |
| prometheus | `i14m104.p.ssafy.io:8088/ani-news/prom/prometheus:v2.51.0` | `prom/prometheus:v2.51.0` |

Dockerfile도 동일하게 수정:

| 파일 | FROM 변경 |
|------|----------|
| `docker/backend/Dockerfile` | `python:3.11-slim` |
| `docker/frontend/Dockerfile` | `node:20-alpine`, `nginx:1.27-alpine` |
| `docker/elasticsearch/Dockerfile` | `docker.elastic.co/elasticsearch/elasticsearch:8.17.0` |
| `docker/airflow/Dockerfile` | `apache/airflow:2.10.4-python3.11` |

### 12.2 포트 충돌

**증상**: `Bind for 0.0.0.0:80: address already in use`

**해결**:
```bash
# 사용 중인 포트 확인
sudo lsof -i :80
# 또는
sudo netstat -tlnp | grep :80

# 프로세스 종료 후 재시작
sudo kill <PID>
```

### 12.3 PostgreSQL 연결 실패

**증상**: `django.db.utils.OperationalError: could not connect to server`

**해결**:
```bash
# PostgreSQL 컨테이너 상태 확인
docker logs ani-postgres

# healthcheck 상태 확인
docker inspect ani-postgres | grep -A5 Health
```

### 12.4 Elasticsearch 메모리 부족

**증상**: ES 컨테이너가 반복적으로 재시작됨

**해결**: `.env`의 `ES_JAVA_OPTS` 값을 시스템 메모리에 맞게 조정:
```env
# 메모리 4GB 이하 시스템
ES_JAVA_OPTS=-Xms256m -Xmx256m

# 메모리 8GB 시스템
ES_JAVA_OPTS=-Xms512m -Xmx512m

# 메모리 16GB 이상
ES_JAVA_OPTS=-Xms1g -Xmx1g
```

Linux에서 vm.max_map_count 설정:
```bash
sudo sysctl -w vm.max_map_count=262144
echo "vm.max_map_count=262144" | sudo tee -a /etc/sysctl.conf
```

### 12.5 Frontend 빌드 실패

**증상**: `pnpm install` 실패

**해결**:
```bash
# node_modules 볼륨 초기화
docker volume rm ani-news_frontend_node_modules
docker compose --profile core up frontend --build
```

### 12.6 Airflow DAG 안 보임

**증상**: Airflow 웹 UI에 DAG가 표시되지 않음

**해결**:
```bash
# DAG 디렉토리 마운트 확인
docker exec ani-airflow-webserver ls /opt/airflow/dags/

# DAG 파싱 에러 확인
docker exec ani-airflow-webserver airflow dags list-import-errors
```

### 12.7 Kafka Consumer 연결 실패

**증상**: Consumer가 Kafka에 연결하지 못함

**해결**:
```bash
# Kafka 상태 확인
docker exec ani-kafka kafka-topics --bootstrap-server localhost:9092 --list

# 토픽이 없으면 수동 생성
docker exec ani-kafka kafka-topics --bootstrap-server localhost:9092 \
  --create --topic news --partitions 3 --replication-factor 1
```

---

## 부록 A. 주요 Django Management Commands

| 명령어 | 설명 |
|--------|------|
| `python manage.py migrate` | DB 마이그레이션 실행 |
| `python manage.py createsuperuser` | 관리자 계정 생성 |
| `python manage.py sync_elasticsearch --full` | PG → ES 전체 동기화 |
| `python manage.py aggregate_stats` | 플랫폼 통계 집계 |
| `python manage.py extract_keywords` | 기사 키워드 추출 |

## 부록 B. 주요 데이터베이스 테이블

| 테이블 | 설명 |
|--------|------|
| `mynews_article` | 뉴스 기사 (title, content, write_date, url, ...) |
| `mynews_category` | 기사 카테고리 (economy, IT_science, politics, ...) |
| `mynews_source` | 뉴스 출처 (연합뉴스, KBS, ...) |
| `mynews_keyword` | 키워드 사전 |
| `mynews_articlekeyword` | 기사-키워드 관계 |
| `mynews_daily_report_snapshot` | 일일 리포트 (unique: report_date) |
| `mynews_period_report_snapshot` | 주간/월간 리포트 (unique: period_type + period_start + period_end) |
| `accounts_user` | 사용자 계정 |
| `token_blacklist_outstandingtoken` | JWT 토큰 관리 |

## 부록 C. 환경별 Docker Compose 명령어 정리

```bash
# 개발 - Core만
docker compose --profile core up --build -d

# 개발 - Core + Pipeline
docker compose --profile core --profile pipeline up --build -d

# 개발 - 전체
docker compose --profile core --profile pipeline --profile monitoring --profile cicd up --build -d

# 프로덕션 - Core만
docker compose -f docker-compose.yml -f docker-compose.prod.yml --profile core up --build -d

# 프로덕션 - 전체
docker compose -f docker-compose.yml -f docker-compose.prod.yml \
  --profile core --profile pipeline --profile monitoring up --build -d

# 중지 (데이터 보존)
docker compose --profile core --profile pipeline down

# 중지 + 볼륨 삭제 (모든 데이터 삭제)
docker compose --profile core --profile pipeline down -v

# 특정 서비스 로그
docker logs -f ani-backend
docker logs -f ani-airflow-worker

# 특정 서비스 재시작
docker compose restart backend

# 특정 서비스 재빌드
docker compose --profile core up --build backend -d
```

---

## 부록 D. 외부 서비스 가입 및 설정 가이드

> 이 프로젝트는 5개의 외부 서비스 API 키가 필요합니다.
> 모든 키는 프로젝트 루트의 `.env` 파일에 설정합니다.

---

### D-1. Google Cloud Console (OAuth 2.0 + Gemini API)

> Google OAuth 소셜 로그인과 Gemini AI 챗봇에 사용됩니다.

#### 1단계: 프로젝트 생성

1. [Google Cloud Console](https://console.cloud.google.com/) 접속
2. 상단 프로젝트 선택 → **새 프로젝트** 클릭
3. 프로젝트 이름 입력 (예: `ANI News`) → **만들기**

#### 2단계: OAuth 2.0 클라이언트 ID 발급

1. 좌측 메뉴 → **API 및 서비스** → **사용자 인증 정보**
2. **+ 사용자 인증 정보 만들기** → **OAuth 클라이언트 ID**
3. 동의 화면 설정이 안 되어 있으면 먼저 설정:
   - **OAuth 동의 화면** → **외부** 선택
   - 앱 이름: `ANI News`
   - 사용자 지원 이메일: 본인 이메일
   - 승인된 도메인: 배포 도메인 (로컬 테스트 시 생략 가능)
   - 범위(Scopes): `openid`, `email`, `profile` 추가
   - 테스트 사용자: 본인 Gmail 추가
4. 다시 **사용자 인증 정보** → **OAuth 클라이언트 ID** 생성:
   - 애플리케이션 유형: **웹 애플리케이션**
   - 이름: `ANI News Web`
   - 승인된 JavaScript 원본:
     ```
     http://localhost
     http://localhost:5173
     https://your-domain.com  (EC2 배포 시)
     ```
   - 승인된 리디렉션 URI:
     ```
     http://localhost
     http://localhost:5173
     https://your-domain.com  (EC2 배포 시)
     ```
5. 생성 완료 → **클라이언트 ID**와 **클라이언트 보안 비밀번호** 복사

#### `.env` 설정

```env
GOOGLE_CLIENT_ID=123456789-xxxx.apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=GOCSPX-xxxxxxxxxxxx
VITE_GOOGLE_CLIENT_ID=123456789-xxxx.apps.googleusercontent.com
GOOGLE_ADMIN_EMAILS=admin@gmail.com    # 관리자로 지정할 Gmail 주소 (콤마 구분으로 여러 개 가능)
```

> **주의:** `GOOGLE_CLIENT_ID`와 `VITE_GOOGLE_CLIENT_ID`는 **동일한 값**입니다.
> `GOOGLE_ADMIN_EMAILS`에 등록된 이메일로 로그인하면 자동으로 관리자 권한이 부여됩니다.

#### 3단계: Gemini API 키 발급

1. [Google AI Studio](https://aistudio.google.com/apikey) 접속
2. **API 키 만들기** 클릭
3. 프로젝트 선택 (위에서 만든 프로젝트) → **API 키 생성**
4. 생성된 API 키 복사

#### `.env` 설정

```env
GEMINI_API_KEY=AIzaSy-xxxxxxxxxxxxxxxxxxxxxxxx
GEMINI_MODEL=gemini-2.5-flash
LLM_TIMEOUT_SECONDS=20
```

> **사용처:** AI 챗봇 대화 (스트리밍 응답), 기사 요약 생성, 의도 분류

---

### D-2. GMS (SSAFY OpenAI 호환 임베딩 서비스)

> 기사 벡터 임베딩 생성에 사용됩니다. SSAFY 교육생 전용 서비스입니다.

#### 발급 방법

1. SSAFY 교육 포털에서 GMS API 키 발급
2. GMS는 OpenAI API와 호환되는 프록시 서비스로, `text-embedding-3-small` 모델을 사용

#### `.env` 설정

```env
GMS_KEY=gms-xxxxxxxxxxxxxxxx
GMS_OPENAI_BASE_URL=https://gms.ssafy.io/gmsapi/api.openai.com/v1
GMS_EMBEDDING_MODEL=text-embedding-3-small
GMS_EMBEDDING_DIMENSIONS=1536
```

> **사용처:** 기사 벡터 임베딩 생성 → pgvector 및 Elasticsearch dense_vector 저장 → 시맨틱 검색/RAG 활용
>
> **SSAFY 외부 사용자:** GMS 대신 OpenAI API를 직접 사용할 수 있습니다. 이 경우:
> ```env
> GMS_KEY=sk-xxxxxxxxxxxxxxxx           # OpenAI API 키
> GMS_OPENAI_BASE_URL=https://api.openai.com/v1  # OpenAI 직접 엔드포인트
> GMS_EMBEDDING_MODEL=text-embedding-3-small
> GMS_EMBEDDING_DIMENSIONS=1536
> ```

---

### D-3. Gmail 앱 비밀번호 (이메일 인증)

> 회원가입 시 이메일 인증 코드 발송에 사용됩니다.

#### 발급 방법

1. [Google 계정 관리](https://myaccount.google.com/) 접속
2. **보안** → **2단계 인증** 활성화 (필수 선행)
3. 2단계 인증 설정 완료 후 → **앱 비밀번호** 검색 또는 [직접 링크](https://myaccount.google.com/apppasswords)
4. 앱 선택: **메일**, 기기 선택: **기타** → 이름 입력 (예: `ANI News`)
5. **생성** → 16자리 앱 비밀번호 복사 (공백 포함 그대로 사용 가능)

#### `.env` 설정

```env
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_HOST_USER=your-email@gmail.com
EMAIL_HOST_PASSWORD=abcd efgh ijkl mnop
DEFAULT_FROM_EMAIL=noreply@aninews.kr
```

> **개발 환경에서 이메일 발송 없이 테스트하려면:**
> ```env
> EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend
> ```
> 이렇게 설정하면 이메일이 실제 발송되지 않고 서버 콘솔에 출력됩니다.

---

### D-4. Airflow Fernet Key

> Airflow 내부에서 연결 정보 및 민감 데이터를 암호화하는 데 사용됩니다.

#### 생성 방법

터미널에서 아래 명령어 실행:

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

또는 Docker로:

```bash
docker run --rm python:3.11-slim pip install cryptography -q && python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

#### `.env` 설정

```env
AIRFLOW_FERNET_KEY=your-generated-fernet-key-here
```

> **주의:** 한 번 설정한 후 변경하면 기존에 암호화된 연결 정보를 복호화할 수 없습니다. 초기 설정 시 안전한 곳에 백업하세요.

---

### D-5. Let's Encrypt SSL 인증서 (EC2 프로덕션 전용)

> HTTPS 배포 시 무료 SSL 인증서 발급에 사용됩니다. 로컬 개발 환경에서는 불필요합니다.

#### 사전 요구사항

- EC2에 도메인이 연결되어 있어야 합니다 (A 레코드 → EC2 퍼블릭 IP)
- EC2 보안그룹에서 80, 443 포트가 열려 있어야 합니다

#### 발급 방법

1. `.env`에 인증서 관리자 이메일 설정:
   ```env
   CERTBOT_EMAIL=admin@your-domain.com
   ```

2. Nginx 프로덕션 설정에서 도메인 확인:
   ```
   docker/nginx/nginx.prod.conf 파일의 server_name을 본인 도메인으로 변경
   ```

3. 최초 인증서 발급:
   ```bash
   docker compose -f docker-compose.yml -f docker-compose.prod.yml run --rm certbot \
     certonly --webroot -w /var/www/certbot \
     --email admin@your-domain.com \
     --agree-tos --no-eff-email \
     -d your-domain.com -d www.your-domain.com
   ```

4. 인증서 자동 갱신은 `certbot` 컨테이너가 12시간마다 자동으로 체크합니다.

---

### 외부 서비스 키 요약

| 서비스 | 환경변수 | 용도 | 필수 여부 |
|--------|----------|------|-----------|
| Google OAuth | `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `VITE_GOOGLE_CLIENT_ID` | 소셜 로그인 | **필수** |
| Google Gemini | `GEMINI_API_KEY` | AI 챗봇, 기사 요약 | **필수** |
| GMS / OpenAI | `GMS_KEY`, `GMS_OPENAI_BASE_URL` | 벡터 임베딩 | **필수** |
| Gmail SMTP | `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` | 이메일 인증 | 선택 (콘솔 백엔드로 대체 가능) |
| Airflow Fernet | `AIRFLOW_FERNET_KEY` | Airflow 암호화 | Pipeline 프로필 사용 시 필수 |
| Let's Encrypt | `CERTBOT_EMAIL` | SSL 인증서 | EC2 프로덕션만 |

---

## 부록 E. 시연 시나리오

> 아래 시나리오는 모든 서비스가 정상 구동된 상태에서 진행합니다.
> 접속 URL: `http://localhost` (로컬) 또는 `https://도메인` (EC2)

---

### 시나리오 1. 비로그인 사용자 — 뉴스 탐색

**목적:** 로그인 없이 뉴스 탐색 및 기사 상세 조회가 가능함을 시연

| 단계 | 동작 | 기대 결과 |
|------|------|-----------|
| 1 | 브라우저에서 메인 페이지(`/`) 접속 | "무엇이든 물어보세요" 검색 허브 화면 표시 |
| 2 | 좌측 사이드바에서 **탐색**(🔍) 클릭 | `/explore` 페이지로 이동, 히어로 기사 + 기사 그리드 표시 |
| 3 | 우측 사이드바 확인 | 날씨 위젯, 환율 정보, 암호화폐 시세 표시 |
| 4 | 기사 카드 하나 클릭 | `/news/:id` 상세 페이지로 이동 |
| 5 | 기사 상세 페이지 확인 | 제목, 출처, 작성일, 조회수, 본문 내용 표시 |
| 6 | **AI 요약** 카드 확인 | AI가 생성한 구조화된 기사 요약 표시 |
| 7 | 하단 **관련 키워드** 확인 | 클릭 가능한 키워드 버튼 목록 표시 |
| 8 | 하단 **관련 기사** 확인 | 연관 기사 썸네일 목록 표시 |
| 9 | 좋아요(♥) 버튼 클릭 | 로그인 필요 안내 모달 표시 |

---

### 시나리오 2. Google OAuth 로그인

**목적:** Google 소셜 로그인을 통한 인증 흐름 시연

| 단계 | 동작 | 기대 결과 |
|------|------|-----------|
| 1 | 우측 상단 **로그인** 버튼 클릭 | Google OAuth 로그인 모달 표시 |
| 2 | **Google 계정으로 로그인** 버튼 클릭 | Google 로그인 팝업 창 열림 |
| 3 | Google 계정 선택 및 권한 승인 | 팝업 닫히고 자동 로그인 완료 |
| 4 | 헤더 확인 | 프로필 아바타 + 닉네임 표시, 로그아웃 버튼 표시 |
| 5 | 사이드바 확인 | 채팅(💬), 통계(📊) 메뉴 활성화 |

---

### 시나리오 3. AI 챗봇 대화

**목적:** Gemini 기반 AI 뉴스 질의응답 및 스트리밍 응답 시연

| 단계 | 동작 | 기대 결과 |
|------|------|-----------|
| 1 | 메인 페이지 검색창에 "최근 AI 관련 뉴스 알려줘" 입력 후 Enter | `/chat` 페이지로 이동, 질문이 자동 전송됨 |
| 2 | AI 응답 확인 | 스트리밍 애니메이션과 함께 AI 답변이 실시간으로 표시 |
| 3 | 답변 하단 **참고 기사** 확인 | 답변의 근거가 된 뉴스 기사 목록 (RAG 기반) |
| 4 | 추가 질문 "그중에서 가장 중요한 뉴스는?" 입력 | 이전 대화 맥락을 유지한 답변 생성 |
| 5 | 좌측 **세션 목록** 확인 | 현재 대화 세션이 목록에 표시됨 |
| 6 | **새 채팅** 버튼 클릭 | 새로운 빈 채팅 세션 생성 |
| 7 | 🎤 음성 입력 버튼 클릭 | 음성 인식 시작 (빨간 펄스 표시), 말하면 텍스트로 변환 |

---

### 시나리오 4. 기사 상세 및 좋아요

**목적:** 로그인 상태에서 기사 상호작용 시연

| 단계 | 동작 | 기대 결과 |
|------|------|-----------|
| 1 | `/explore`에서 기사 클릭하여 상세 페이지 진입 | 기사 상세 페이지 표시 |
| 2 | ♥ **좋아요** 버튼 클릭 | 좋아요 수 +1 증가, 버튼 활성화 상태로 변경 |
| 3 | 다시 ♥ 클릭 | 좋아요 취소, 수 -1 감소 |
| 4 | **원문 보기** 링크 클릭 | 새 탭에서 원본 기사 사이트 열림 |
| 5 | 뒤로가기 후 다른 기사 탐색 | 읽기 시간이 자동으로 백엔드에 기록됨 |

---

### 시나리오 5. 사용자 통계 (Analytics)

**목적:** 개인화된 뉴스 소비 통계 대시보드 시연

| 단계 | 동작 | 기대 결과 |
|------|------|-----------|
| 1 | 사이드바에서 **통계**(📊) 클릭 | `/analytics` 페이지로 이동 |
| 2 | 상단 요약 카드 확인 | 월간 기사 수, 상위 카테고리, 총 읽기 시간, 연속 열람일 표시 |
| 3 | **관심 분야 분포** 차트 확인 | 도넛 차트로 카테고리별 읽기 비율 표시 |
| 4 | **인기 키워드** 차트 확인 | 가로 막대 차트로 자주 본 키워드 순위 표시 |
| 5 | **뉴스 타임라인** 확인 | 최근 읽은 기사 목록 (시간, 제목, 카테고리, 읽기 시간) |
| 6 | 타임라인 기사 클릭 | 해당 기사 상세 페이지로 이동 |

---

### 시나리오 6. 프로필 및 설정

**목적:** 사용자 프로필 수정 및 AI 맞춤 설정 시연

| 단계 | 동작 | 기대 결과 |
|------|------|-----------|
| 1 | 우측 상단 **프로필** 클릭 → `/profile` | 프로필 카드 (아바타, 닉네임, 이메일) 표시 |
| 2 | **수정** 버튼 클릭 → 닉네임 변경 → **저장** | 닉네임이 변경되고 헤더에도 반영 |
| 3 | 우측 상단 ⚙️ 아이콘 클릭 → `/settings` | 설정 페이지 표시 |
| 4 | **맞춤 지시사항** 입력: "항상 한 줄 요약을 먼저 해줘" → 저장 | 저장 성공 메시지 표시 |
| 5 | **응답 언어** 를 English로 변경 → 저장 | 저장 성공, 이후 AI 답변이 영어로 생성 |
| 6 | 채팅 페이지에서 새 질문 | 맞춤 지시사항이 반영된 AI 답변 (한 줄 요약 포함) |

---

### 시나리오 7. 관리자 대시보드

**목적:** 플랫폼 전체 통계 및 리포트 조회 시연

> 사전 조건: 관리자 계정으로 로그인 (`GOOGLE_ADMIN_EMAILS`에 등록된 이메일)

| 단계 | 동작 | 기대 결과 |
|------|------|-----------|
| 1 | 사이드바에서 **관리자**(⚙️) 클릭 | `/admin` 관리자 대시보드 표시 |
| 2 | 상단 **기간 탭** 확인 | 1일 / 7일 / 30일 / 90일 / 1년 탭 표시 |
| 3 | **KPI 카드** 확인 | 핵심 지표 (사용자 수, 기사 수 등) 그라디언트 카드로 표시 |
| 4 | **사용자 트렌드 차트** 확인 | 일별 활성 사용자 수 라인 차트 |
| 5 | **카테고리 분포 차트** 확인 | 전체 기사의 카테고리별 파이 차트 |
| 6 | **인기 기사 TOP 10** 확인 | 조회수 기준 상위 기사 목록 |
| 7 | **인기 키워드** 차트 확인 | 전체 플랫폼 키워드 바 차트 |
| 8 | 기간 탭 **7일** 클릭 | 주간 리포트 데이터로 전환, 모든 차트 갱신 |
| 9 | 기간 탭 **30일** 클릭 | 월간 리포트 데이터로 전환 |
| 10 | 하단 **시간대별 활동 분포** 확인 | 시간대별 기사 수집/조회 분포 차트 |
| 11 | **출처별 분포** 차트 확인 | 뉴스 출처(언론사)별 기사 수 차트 |
| 12 | **시스템 상태** 위젯 확인 | 플랫폼 서비스 상태 표시 |

---

### 시나리오 8. 다크 모드

**목적:** 다크/라이트 테마 전환 시연

| 단계 | 동작 | 기대 결과 |
|------|------|-----------|
| 1 | 현재 라이트 모드 상태에서 화면 확인 | 밝은 배경 + 어두운 텍스트 |
| 2 | 다크 모드 토글 클릭 | 전체 UI가 어두운 배경으로 전환 |
| 3 | 각 페이지 이동하며 확인 | 탐색, 채팅, 통계, 관리자 모두 다크 테마 적용 |

---

### 시나리오 9. 로그아웃

**목적:** 정상적인 로그아웃 흐름 시연

| 단계 | 동작 | 기대 결과 |
|------|------|-----------|
| 1 | 우측 상단 **로그아웃** 버튼 클릭 | 즉시 로그아웃 처리 |
| 2 | 헤더 확인 | 로그인 버튼으로 변경 |
| 3 | 사이드바 확인 | 채팅, 통계, 관리자 메뉴 비활성화 |
| 4 | `/chat` 직접 접근 시도 | 로그인 모달 표시 후 홈으로 리다이렉트 |

---

### 시연 권장 순서

```
시나리오 1 (비로그인 탐색)
    ↓
시나리오 2 (Google 로그인)
    ↓
시나리오 3 (AI 챗봇)
    ↓
시나리오 4 (기사 좋아요)
    ↓
시나리오 5 (사용자 통계)
    ↓
시나리오 6 (프로필/설정)
    ↓
시나리오 7 (관리자 대시보드)
    ↓
시나리오 8 (다크 모드)
    ↓
시나리오 9 (로그아웃)
```

> 전체 시연 예상 소요 시간: **10~15분**
