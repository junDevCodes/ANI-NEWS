# ANI News Intelligence - 설치 및 실행 가이드

> **최종 갱신일**: 2026-02-11

---

## 사전 요구사항

- Docker Desktop 4.x+ (필수)
- Git
- (선택) Python 3.11+ — Docker 없이 백엔드 직접 실행 시
- (선택) Node.js 20+ + pnpm 10+ — Docker 없이 프론트엔드 직접 실행 시 (`corepack enable && corepack prepare pnpm@latest --activate`)

---

## 변경사항 요약 (2026-02-11)

이전과 달리 Docker Compose 파일이 **3개로 분리**되었고, 모든 서비스에 **profile**이 적용되었습니다.

| 파일 | 용도 | 적용 방식 |
|------|------|-----------|
| `docker-compose.yml` | 기본 서비스 정의 (공통) | 항상 읽힘 |
| `docker-compose.override.yml` | **개발** 오버라이드 | `-f` 없이 실행하면 **자동 적용** |
| `docker-compose.prod.yml` | **프로덕션** 오버라이드 | `-f`로 **명시적 지정** 필요 |

| Profile | 포함 서비스 |
|---------|-------------|
| `core` | postgres, redis, elasticsearch, es-init, backend, frontend, nginx |
| `pipeline` | kafka, schema-registry, kafka-init, kibana, hdfs-*, airflow-* |
| `monitoring` | prometheus, grafana, node_exporter |
| `cicd` | jenkins |

> **핵심**: `--profile` 없이 실행하면 **아무 서비스도 안 뜹니다.**

---

## 1. 환경 설정

```bash
git clone <repository-url>
cd SSAFY_2nd_Semester_1_PJT

# .env 파일 생성 (최초 1회)
cp .env.example .env
# → .env 열어서 GEMINI_API_KEY / GMS_KEY 등 필요한 API 키만 수정
```

---

## 2. Docker 명령어 — 개발 환경

### 기본 원칙

- `docker compose`만 치면 `docker-compose.yml` + `docker-compose.override.yml` 자동 합산
- 항상 `--profile <이름>` 필수

### 서비스 시작

```bash
# === 핵심 서비스만 (가장 자주 사용) ===
# PG + Redis + ES + Backend(runserver) + Frontend(Vite HMR) + Nginx
docker compose --profile core up -d --build

# === 포그라운드 실행 (로그 실시간 확인) ===
docker compose --profile core up --build

# === 핵심 + 파이프라인 (Kafka, Airflow, HDFS 포함) ===
docker compose --profile core --profile pipeline up -d --build

# === 전체 서비스 (모니터링 포함) ===
docker compose --profile core --profile pipeline --profile monitoring up -d --build

# === 전체 + Jenkins ===
docker compose --profile core --profile pipeline --profile monitoring --profile cicd up -d --build
```

### 서비스 중지

```bash
# === 컨테이너만 중지 (데이터 유지) ===
docker compose --profile core down

# === 컨테이너 + 볼륨 삭제 (DB 데이터 초기화!) ===
docker compose --profile core down -v

# === 전체 프로필 중지 ===
docker compose --profile core --profile pipeline --profile monitoring down

# === 전체 프로필 + 볼륨 삭제 (완전 초기화) ===
docker compose --profile core --profile pipeline --profile monitoring down -v
```

> **주의**: `down`할 때도 `up`할 때 썼던 `--profile`을 동일하게 지정해야 합니다.
> `--profile core`로 올렸으면 `--profile core`로 내려야 합니다.

### 특정 서비스만 재시작

```bash
# 백엔드만 재빌드 + 재시작
docker compose --profile core up -d --build backend

# 프론트엔드만 재시작 (빌드 없이)
docker compose --profile core restart frontend

# 특정 서비스만 중지
docker compose --profile core stop backend
```

### 로그 확인

```bash
# 전체 로그 (실시간)
docker compose --profile core logs -f

# 특정 서비스 로그
docker compose --profile core logs -f backend
docker compose --profile core logs -f frontend
docker compose --profile core logs -f postgres

# 최근 100줄만
docker compose --profile core logs --tail 100 backend
```

### 상태 확인

```bash
# 실행 중인 컨테이너 목록
docker compose --profile core ps

# 전체 프로필 상태
docker compose --profile core --profile pipeline --profile monitoring ps

# 특정 서비스 헬스체크 상태
docker inspect --format='{{.State.Health.Status}}' ani-backend
```

### 컨테이너 내부 접근

```bash
# 백엔드 셸 접속
docker compose --profile core exec backend bash

# Django 관리 명령어 직접 실행
docker compose --profile core exec backend python manage.py migrate
docker compose --profile core exec backend python manage.py createsuperuser
docker compose --profile core exec backend python manage.py seed_data
docker compose --profile core exec backend python manage.py setup_demo

# PostgreSQL 접속
docker compose --profile core exec postgres psql -U ssafy -d custom_news

# Redis CLI 접속
docker compose --profile core exec redis redis-cli
```

### 이미지/볼륨 정리

```bash
# 미사용 이미지 정리
docker image prune -f

# 미사용 볼륨 정리 (주의: 데이터 삭제!)
docker volume prune -f

# 전부 초기화 (이미지 + 볼륨 + 네트워크)
docker compose --profile core --profile pipeline --profile monitoring down -v --rmi all
```

---

## 3. Docker 명령어 — 프로덕션 환경 (EC2)

### 기본 원칙

- 반드시 `-f docker-compose.yml -f docker-compose.prod.yml` 두 파일 지정
- `override.yml`은 **자동 적용되지 않음** (`-f`를 명시하면 override 무시됨)
- 편의를 위해 변수로 묶어 사용 권장

```bash
# 자주 쓸 명령 프리픽스 (셸 별칭 권장)
PROD="docker compose -f docker-compose.yml -f docker-compose.prod.yml"
```

### 서비스 시작

```bash
# === 핵심 서비스 ===
docker compose -f docker-compose.yml -f docker-compose.prod.yml \
  --profile core up -d --build

# === 전체 서비스 ===
docker compose -f docker-compose.yml -f docker-compose.prod.yml \
  --profile core --profile pipeline --profile monitoring up -d --build

# === 전체 + Jenkins ===
docker compose -f docker-compose.yml -f docker-compose.prod.yml \
  --profile core --profile pipeline --profile monitoring --profile cicd \
  up -d --build
```

### 서비스 중지

```bash
# 컨테이너만 중지
docker compose -f docker-compose.yml -f docker-compose.prod.yml \
  --profile core down

# 컨테이너 + 볼륨 삭제
docker compose -f docker-compose.yml -f docker-compose.prod.yml \
  --profile core down -v
```

### 로그 / 상태

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml \
  --profile core logs -f backend

docker compose -f docker-compose.yml -f docker-compose.prod.yml \
  --profile core ps
```

### 마이그레이션 (프로덕션)

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml \
  --profile core run --rm backend python manage.py migrate --noinput
```

---

## 4. 헬퍼 스크립트 (간편 실행)

위 명령어가 길어서, 헬퍼 스크립트를 제공합니다.

### 개발 환경

```bash
# Linux/Mac
bash scripts/dev-up.sh          # core만 시작
bash scripts/dev-up.sh --all    # 전체 시작

# Windows PowerShell
.\scripts\dev-up.ps1            # core만 시작
.\scripts\dev-up.ps1 -All       # 전체 시작
```

### 프로덕션 환경 (EC2)

```bash
# 최초 SSL 인증서 발급
bash scripts/init-ssl.sh

# 배포
bash scripts/prod-deploy.sh           # core만
bash scripts/prod-deploy.sh --full    # 전체
```

---

## 5. 접속 URL

### 개발 환경

| URL | 설명 |
|-----|------|
| `http://localhost` | 프론트엔드 (nginx 프록시, Vite HMR) |
| `http://localhost/api/` | 백엔드 API (nginx 프록시) |
| `http://localhost:5173` | 프론트엔드 직접 접속 |
| `http://localhost:8000` | 백엔드 직접 접속 |
| `http://localhost:8000/api/schema/swagger/` | Swagger UI |
| `http://localhost:9200` | Elasticsearch |
| `http://localhost:5601` | Kibana |
| `http://localhost:9090` | Prometheus |
| `http://localhost:3000` | Grafana |
| `http://localhost:8080` | Jenkins |
| `http://localhost:8181` | Airflow |

### 프로덕션 환경

| URL | 설명 |
|-----|------|
| `https://bestai.kro.kr` | 프론트엔드 |
| `https://bestai.kro.kr/api/` | 백엔드 API |
| `https://bestai.kro.kr/grafana/` | Grafana |
| `https://bestai.kro.kr/airflow/` | Airflow |
| `https://bestai.kro.kr/kibana/` | Kibana |
| `https://bestai.kro.kr/jenkins/` | Jenkins |
| `https://bestai.kro.kr/prometheus/` | Prometheus |

---

## 6. 이전 명령어 → 새 명령어 대조표

| 이전 (변경 전) | 현재 (변경 후) | 비고 |
|----------------|----------------|------|
| `docker-compose up -d` | `docker compose --profile core up -d` | profile 필수 |
| `docker-compose up -d --build` | `docker compose --profile core up -d --build` | 동일 |
| `docker-compose down` | `docker compose --profile core down` | profile 필수 |
| `docker-compose down -v` | `docker compose --profile core down -v` | profile 필수 |
| `docker-compose logs -f` | `docker compose --profile core logs -f` | 동일 |
| `docker-compose ps` | `docker compose --profile core ps` | 동일 |
| `docker-compose restart backend` | `docker compose --profile core restart backend` | 동일 |
| `docker-compose exec backend bash` | `docker compose --profile core exec backend bash` | 동일 |
| (없음, 단일 파일) | `docker compose -f ... -f docker-compose.prod.yml ...` | 프로덕션 신규 |

> **참고**: `docker-compose` (하이픈)과 `docker compose` (스페이스) 모두 동작합니다.
> Docker Compose V2부터 `docker compose` (스페이스)가 공식 권장입니다.

---

## 7. Docker 없이 직접 실행 (로컬 개발)

Docker 없이 백엔드/프론트엔드를 직접 실행할 수도 있습니다.
이 경우 PostgreSQL, Redis, Elasticsearch는 별도로 Docker로 띄워야 합니다.

```bash
# DB만 Docker로 실행
docker compose --profile core up -d postgres redis elasticsearch es-init
```

### 백엔드

```bash
cd backend
python -m venv venv

# Windows (Git Bash)
. venv/Scripts/activate

# Linux/Mac
source venv/bin/activate

pip install -r requirements.txt
python manage.py migrate
python manage.py seed_data       # 시드 데이터
python manage.py runserver 8000
```

### 프론트엔드

```bash
cd frontend
pnpm install
pnpm dev
```

### 테스트

```bash
# 백엔드 테스트 (SQLite in-memory, Docker 불필요)
cd backend
DJANGO_SETTINGS_MODULE=config.settings.testing python manage.py test -v 2

# 프론트엔드 타입체크
cd frontend
pnpm type-check
```

---

## 8. 트러블슈팅

### `--profile` 빠뜨려서 아무것도 안 뜸

```bash
# ❌ 아무것도 시작 안됨
docker compose up -d

# ✅ profile 지정 필수
docker compose --profile core up -d
```

### `down`했는데 컨테이너가 안 내려감

```bash
# up할 때 쓴 profile과 동일하게 지정
# ❌ core로 올렸는데 profile 없이 내리면 안됨
docker compose down

# ✅ 올릴 때 쓴 profile 동일하게
docker compose --profile core down

# 또는 강제로 전부 내리기
docker compose --profile core --profile pipeline --profile monitoring --profile cicd down
```

### 포트 충돌 (다른 프로그램이 포트 점유)

```bash
# 어떤 프로세스가 포트를 점유하는지 확인
# Windows
netstat -ano | findstr :8000

# Linux/Mac
lsof -i :8000
```

### DB 데이터 완전 초기화

```bash
docker compose --profile core down -v
docker compose --profile core up -d --build
# → postgres 볼륨이 삭제되어 init.sql부터 다시 실행됨
```

### ES 인덱스 재생성

```bash
# es-init 컨테이너를 다시 실행
docker compose --profile core run --rm es-init
```

### Kafka 토픽 확인

```bash
docker compose --profile pipeline exec kafka \
  kafka-topics --bootstrap-server localhost:9092 --list
```

### 이미지 캐시 문제 (코드 변경이 반영 안됨)

```bash
# 캐시 무시하고 완전 재빌드
docker compose --profile core build --no-cache
docker compose --profile core up -d
```
