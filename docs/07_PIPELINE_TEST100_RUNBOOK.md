# 07. PIPELINE TEST100 RUNBOOK (로컬 Docker)

## 0. 목적
- `dataset/test_100.csv` 기준으로 로컬 Docker 파이프라인을 검증한다.
- 적재 경로를 `PG/ES 동기` + `HDFS 비동기`로 분리해 병목을 줄인다.
- 리포트는 HDFS 상태와 분리해 `DB 기준`으로 생성/조회한다.
- 누락 리포트 자동 탐지(`report_missing_scan_dag`)와 수동 비동기 생성 API를 검증한다.

## 1. 사전 조건
- OS: Windows + Git Bash
- 프로젝트 루트: `~/Desktop/S14P11M104`
- 테스트 날짜: `2025-10-10`

```bash
cd ~/Desktop/S14P11M104
COMPOSE="docker compose --profile core --profile pipeline"
```

## 2. 초기화/기동
```bash
$COMPOSE down -v --remove-orphans
$COMPOSE up -d
$COMPOSE run --rm airflow-init
$COMPOSE run --rm hdfs-init
$COMPOSE run --rm kafka-init
$COMPOSE run --rm es-init
$COMPOSE up -d airflow-webserver airflow-scheduler airflow-worker
$COMPOSE exec backend bash -lc "cd /app && python manage.py migrate"
$COMPOSE ps
```

## 3. 데이터셋 준비
```bash
mkdir -p data-pipeline/datasets
cp dataset/test_100.csv data-pipeline/datasets/test_100.csv
```

## 4. 토픽 준비
```bash
NEWS_TOPIC="news_test100_$(date +%Y%m%d%H%M%S)"
HDFS_SYNC_TOPIC="news.hdfs-sync.test100_$(date +%Y%m%d%H%M%S)"
FAST_GROUP="test100-fast-$(date +%Y%m%d%H%M%S)"
HDFS_GROUP="test100-hdfs-$(date +%Y%m%d%H%M%S)"

$COMPOSE exec kafka kafka-topics \
  --bootstrap-server kafka:29092 \
  --create --if-not-exists \
  --topic "$NEWS_TOPIC" \
  --partitions 1 \
  --replication-factor 1

$COMPOSE exec kafka kafka-topics \
  --bootstrap-server kafka:29092 \
  --create --if-not-exists \
  --topic "$HDFS_SYNC_TOPIC" \
  --partitions 1 \
  --replication-factor 1
```

## 5. 적재 실행 (분리 경로)

### 5-1. Producer 실행
```bash
$COMPOSE exec airflow-webserver bash -lc \
  "cd /opt/airflow/data-pipeline && \
   KAFKA_TOPIC_NEWS=$NEWS_TOPIC python producer/dataset_loader.py datasets/test_100.csv"
```

### 5-2. Fast Consumer 실행 (PG/ES 동기, HDFS 큐잉)
```bash
$COMPOSE exec airflow-webserver bash -lc \
  "cd /opt/airflow/data-pipeline && \
   KAFKA_TOPIC_NEWS=$NEWS_TOPIC \
   KAFKA_TOPIC_HDFS_SYNC=$HDFS_SYNC_TOPIC \
   python consumer/news_consumer.py \
   --max-messages 100 \
   --group-id $FAST_GROUP \
   --skip-hdfs \
   --hdfs-sync-topic $HDFS_SYNC_TOPIC"
```

### 5-3. HDFS Consumer 실행 (비동기 저장 전용)
```bash
$COMPOSE exec airflow-webserver bash -lc \
  "cd /opt/airflow/data-pipeline && \
   KAFKA_TOPIC_NEWS=$HDFS_SYNC_TOPIC \
   python consumer/news_consumer.py \
   --max-messages 100 \
   --group-id $HDFS_GROUP \
   --skip-pg \
   --skip-es"
```

## 6. 적재 검증

### 6-1. PostgreSQL
```bash
$COMPOSE exec -T postgres bash -lc \
  'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT COUNT(*) total, COUNT(DISTINCT canonical_url) uniq_canonical_url FROM mynews_article WHERE write_date::date = '\''2025-10-10'\'';"'
```

### 6-2. Elasticsearch
```bash
curl -s "http://localhost:9200/news/_count?pretty"
curl -s "http://localhost:9200/news/_search?size=5&sort=write_date:desc&pretty"
```

### 6-3. HDFS
```bash
MSYS_NO_PATHCONV=1 $COMPOSE exec -T hdfs-namenode hdfs dfs -count /user/news/realtime
MSYS_NO_PATHCONV=1 $COMPOSE exec -T hdfs-namenode hdfs dfs -ls /user/news/realtime | grep 20251010_ | wc -l
```

### 6-4. Consumer Lag
```bash
$COMPOSE exec kafka kafka-consumer-groups --bootstrap-server kafka:29092 --group "$FAST_GROUP" --describe
$COMPOSE exec kafka kafka-consumer-groups --bootstrap-server kafka:29092 --group "$HDFS_GROUP" --describe
```

성공 기준:
- `PG=100`, `ES=100`, `HDFS=100`
- Fast/HDFS group lag가 최종적으로 `0`으로 수렴

## 7. 리포트 생성/조회 (DB 기준 고정)

### 7-1. Daily 생성 (DB + 선택 JSON 출력)
```bash
$COMPOSE exec airflow-webserver bash -lc \
  "cd /opt/airflow/data-pipeline && \
   python batch/spark_daily_report.py \
   --period daily \
   --date 2025-10-10 \
   --use-db \
   --use-spark \
   --output-dir /opt/airflow/data-pipeline/batch/daily_reports"
```

### 7-2. Weekly/Monthly/Yearly 롤업 생성
```bash
$COMPOSE exec airflow-webserver bash -lc \
  "cd /opt/airflow/data-pipeline && \
   python batch/spark_daily_report.py --period week --date 2025-10-10 --use-db --dry-run"
$COMPOSE exec airflow-webserver bash -lc \
  "cd /opt/airflow/data-pipeline && \
   python batch/spark_daily_report.py --period month --date 2025-10-10 --use-db --dry-run"
$COMPOSE exec airflow-webserver bash -lc \
  "cd /opt/airflow/data-pipeline && \
   python batch/spark_daily_report.py --period year --date 2025-10-10 --use-db --dry-run"
```

### 7-3. Snapshot 확인
```bash
$COMPOSE exec -T postgres bash -lc \
  'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT report_date, analysis_engine, total_articles, updated_at FROM mynews_daily_report_snapshot ORDER BY report_date DESC LIMIT 5;"'

$COMPOSE exec -T postgres bash -lc \
  'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT period_type, period_start, period_end, total_articles, updated_at FROM mynews_period_report_snapshot ORDER BY period_end DESC LIMIT 5;"'
```

## 8. 관리자 API 검증
```bash
ADMIN_TOKEN="<관리자_ACCESS_TOKEN>"

# Daily 조회
curl -s -H "Authorization: Bearer $ADMIN_TOKEN" \
  "http://localhost:8000/api/v1/dashboard/admin/daily?date=2025-10-10"

# Periodic 조회
curl -s -H "Authorization: Bearer $ADMIN_TOKEN" \
  "http://localhost:8000/api/v1/dashboard/admin/periodic?period=week&date=2025-10-10"

# 미생성 날짜 비동기 생성 요청
curl -s -X POST -H "Authorization: Bearer $ADMIN_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"date":"2025-10-11","use_db":true}' \
  "http://localhost:8000/api/v1/dashboard/admin/daily/generate"

# 기간/일자 공용 비동기 생성 요청 (권장)
curl -s -X POST -H "Authorization: Bearer $ADMIN_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"period":"week","date":"2025-10-10","use_db":true,"use_spark":true}' \
  "http://localhost:8000/api/v1/dashboard/admin/report/generate"
```

참고:
- `POST /api/v1/dashboard/admin/daily/generate`는 하위호환 경로다.
- 신규 운영 기준은 `POST /api/v1/dashboard/admin/report/generate`를 사용한다.

## 9. 누락 리포트 자동 탐지 DAG 점검
```bash
# DAG 등록 확인
$COMPOSE exec airflow-webserver airflow dags list | grep report_

# 누락 스캔 DAG 수동 실행
$COMPOSE exec airflow-webserver airflow dags trigger report_missing_scan_dag

# 최근 실행 결과 확인
$COMPOSE exec airflow-webserver airflow dags list-runs -d report_missing_scan_dag | head
$COMPOSE exec airflow-webserver airflow dags list-runs -d report_generate_dag | head
```

## 10. 트러블슈팅

### 10-1. `AUTH_REQUIRED`
- 원인: 만료/잘못된 토큰
- 조치: 재로그인 후 새 access token으로 재시도

### 10-2. `No FileSystem for scheme "C"`
- 원인: Git Bash 경로 변환
- 조치:
```bash
MSYS_NO_PATHCONV=1 $COMPOSE exec -T hdfs-namenode hdfs dfs -ls /user/news/realtime
```

### 10-3. HDFS가 느려 Fast 경로가 지연되는 것처럼 보일 때
- Fast consumer는 `--skip-hdfs`로 동작하므로 PG/ES 완료가 우선이다.
- HDFS는 별도 group lag로 수렴 여부를 확인한다.

### 10-4. 리포트가 HDFS 상태에 영향받는 것처럼 보일 때
- 리포트 명령에 `--use-db`를 명시해 DB 기준으로 생성한다.
- DAG 실행은 기본적으로 `use_db=true` 정책을 사용한다.

### 10-5. 누락 자동 생성이 동작하지 않는 경우
- `report_missing_scan_dag` 실행 로그에서 `trigger_failed` 여부를 확인한다.
- backend/airflow 환경변수 확인:
```bash
$COMPOSE exec backend bash -lc "echo AIRFLOW_DAG_REPORT_GENERATE_ID=\$AIRFLOW_DAG_REPORT_GENERATE_ID && echo REPORT_MISSING_SCAN_DAYS=\$REPORT_MISSING_SCAN_DAYS"
$COMPOSE exec airflow-webserver bash -lc "echo AIRFLOW_DAG_REPORT_GENERATE_ID=\$AIRFLOW_DAG_REPORT_GENERATE_ID && echo REPORT_MISSING_SCAN_DAYS=\$REPORT_MISSING_SCAN_DAYS"
```
