# 09. PIPELINE SERVER RUNBOOK (서버 환경)

## 0. 목적
- 서버 환경에서 대량 적재를 `PG/ES 동기 + HDFS 비동기`로 분리 운영한다.
- 일/주/월/년 리포트를 DB 기준으로 생성/조회한다.
- 관리자 API(`daily`, `periodic`, `report/generate`)와 누락 자동 탐지 DAG를 운영 관점에서 검증한다.

## 1. 기본 변수
```bash
cd /srv/S14P11M104
COMPOSE="docker compose --profile core --profile pipeline"
```

## 2. 상태 점검
```bash
$COMPOSE ps
$COMPOSE logs --tail=150 backend
$COMPOSE logs --tail=150 airflow-webserver
$COMPOSE logs --tail=150 kafka
$COMPOSE exec backend bash -lc "cd /app && python manage.py migrate"
```

## 3. 적재 실행 (운영 권장: split path)

### 3-1. 토픽/그룹 준비
```bash
NEWS_TOPIC="news_srv_$(date +%Y%m%d%H%M%S)"
HDFS_SYNC_TOPIC="news.hdfs-sync.srv_$(date +%Y%m%d%H%M%S)"
FAST_GROUP="srv-fast-$(date +%Y%m%d%H%M%S)"
HDFS_GROUP="srv-hdfs-$(date +%Y%m%d%H%M%S)"

$COMPOSE exec kafka kafka-topics \
  --bootstrap-server kafka:29092 \
  --create --if-not-exists \
  --topic "$NEWS_TOPIC" \
  --partitions 3 \
  --replication-factor 1

$COMPOSE exec kafka kafka-topics \
  --bootstrap-server kafka:29092 \
  --create --if-not-exists \
  --topic "$HDFS_SYNC_TOPIC" \
  --partitions 3 \
  --replication-factor 1
```

### 3-2. Producer
```bash
$COMPOSE exec airflow-webserver bash -lc \
  "cd /opt/airflow/data-pipeline && \
   KAFKA_TOPIC_NEWS=$NEWS_TOPIC python producer/dataset_loader.py datasets/test_100.csv"
```

### 3-3. Fast Consumer (PG/ES 동기)
```bash
$COMPOSE exec airflow-webserver bash -lc \
  "cd /opt/airflow/data-pipeline && \
   KAFKA_TOPIC_NEWS=$NEWS_TOPIC \
   KAFKA_TOPIC_HDFS_SYNC=$HDFS_SYNC_TOPIC \
   python consumer/news_consumer.py \
   --group-id $FAST_GROUP \
   --skip-hdfs \
   --hdfs-sync-topic $HDFS_SYNC_TOPIC \
   --batch-size 100"
```

### 3-4. HDFS Consumer (비동기 저장 전용)
```bash
$COMPOSE exec airflow-webserver bash -lc \
  "cd /opt/airflow/data-pipeline && \
   KAFKA_TOPIC_NEWS=$HDFS_SYNC_TOPIC \
   python consumer/news_consumer.py \
   --group-id $HDFS_GROUP \
   --skip-pg \
   --skip-es \
   --batch-size 100"
```

## 4. 적재 검증

### 4-1. PostgreSQL
```bash
$COMPOSE exec -T postgres bash -lc \
  'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT COUNT(*) total, COUNT(DISTINCT canonical_url) uniq_canonical_url FROM mynews_article;"'
```

### 4-2. Elasticsearch
```bash
curl -s "http://127.0.0.1:9200/news/_count?pretty"
curl -s "http://127.0.0.1:9200/news/_search?size=5&sort=write_date:desc&pretty"
```

### 4-3. HDFS
```bash
$COMPOSE exec -T hdfs-namenode hdfs dfs -count /user/news/realtime
```

### 4-4. Consumer Lag
```bash
$COMPOSE exec kafka kafka-consumer-groups --bootstrap-server kafka:29092 --group "$FAST_GROUP" --describe
$COMPOSE exec kafka kafka-consumer-groups --bootstrap-server kafka:29092 --group "$HDFS_GROUP" --describe
```

운영 기준:
- 서비스 가용성 판단은 `PG/ES 완료` 기준
- HDFS는 비동기 수렴(`lag -> 0`) 기준

## 5. 리포트 생성 (DB 기준)

### 5-1. Daily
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

### 5-2. Weekly / Monthly / Yearly
```bash
$COMPOSE exec airflow-webserver bash -lc \
  "cd /opt/airflow/data-pipeline && python batch/spark_daily_report.py --period week --date 2025-10-10 --use-db"
$COMPOSE exec airflow-webserver bash -lc \
  "cd /opt/airflow/data-pipeline && python batch/spark_daily_report.py --period month --date 2025-10-10 --use-db"
$COMPOSE exec airflow-webserver bash -lc \
  "cd /opt/airflow/data-pipeline && python batch/spark_daily_report.py --period year --date 2025-10-10 --use-db"
```

### 5-3. Snapshot 확인
```bash
$COMPOSE exec -T postgres bash -lc \
  'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT report_date, analysis_engine, total_articles, updated_at FROM mynews_daily_report_snapshot ORDER BY report_date DESC LIMIT 5;"'

$COMPOSE exec -T postgres bash -lc \
  'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT period_type, period_start, period_end, total_articles, updated_at FROM mynews_period_report_snapshot ORDER BY period_end DESC LIMIT 10;"'
```

## 6. 관리자 API 검증
```bash
ADMIN_TOKEN="<관리자_ACCESS_TOKEN>"

# Daily 조회
curl -s -H "Authorization: Bearer $ADMIN_TOKEN" \
  "http://127.0.0.1:8000/api/v1/dashboard/admin/daily?date=2025-10-10"

# Periodic 조회
curl -s -H "Authorization: Bearer $ADMIN_TOKEN" \
  "http://127.0.0.1:8000/api/v1/dashboard/admin/periodic?period=week&date=2025-10-10"

# 미생성 날짜 비동기 생성 요청
curl -s -X POST -H "Authorization: Bearer $ADMIN_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"date":"2025-10-11","use_db":true}' \
  "http://127.0.0.1:8000/api/v1/dashboard/admin/daily/generate"

# 기간/일자 공용 비동기 생성 요청 (권장)
curl -s -X POST -H "Authorization: Bearer $ADMIN_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"period":"month","date":"2025-10-10","use_db":true,"use_spark":true}' \
  "http://127.0.0.1:8000/api/v1/dashboard/admin/report/generate"
```

운영 기준:
- `POST /api/v1/dashboard/admin/daily/generate`는 하위호환 경로다.
- 신규 자동/수동 보정은 `POST /api/v1/dashboard/admin/report/generate`를 사용한다.

## 7. 누락 자동 탐지 DAG 운영
```bash
# DAG 등록 확인
$COMPOSE exec airflow-webserver airflow dags list | grep report_

# 야간 스캔 DAG 수동 실행 (점검용)
$COMPOSE exec airflow-webserver airflow dags trigger report_missing_scan_dag

# 실행 내역 확인
$COMPOSE exec airflow-webserver airflow dags list-runs -d report_missing_scan_dag | head
$COMPOSE exec airflow-webserver airflow dags list-runs -d report_generate_dag | head
```

## 8. 관리자 자동 승격 점검
```bash
$COMPOSE exec backend bash -lc "echo GOOGLE_ADMIN_EMAILS=\$GOOGLE_ADMIN_EMAILS"
$COMPOSE up -d --force-recreate backend
$COMPOSE exec -T postgres bash -lc \
  'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT email, role FROM mynews_user WHERE email='\''ssafyaninews@gmail.com'\'';"'
```

## 9. 트러블슈팅

### 9-1. Fast는 끝났는데 HDFS만 느린 경우
- 정상 시나리오일 수 있다.
- HDFS group lag 추이를 보고 수렴 여부를 판단한다.

### 9-2. HDFS 충돌회피 로그가 많은 경우
- 파일명 충돌 회피 동작이 정상 작동 중이다.
- `HDFS 충돌회피` 카운트와 `HDFS 성공/실패`를 같이 본다.

### 9-3. 리포트가 안 보이는 경우
- daily 먼저 생성되어야 week/month/year 롤업이 정확하다.
- 리포트 생성 시 `--use-db`를 명시한다.

### 9-4. `AUTH_REQUIRED`
- 토큰 만료 또는 잘못된 토큰이다.
- 관리자 계정으로 재로그인 후 새 token으로 재호출한다.

### 9-5. Airflow trigger 실패
```bash
$COMPOSE exec backend bash -lc "echo AIRFLOW_API_URL=\$AIRFLOW_API_URL && echo AIRFLOW_DAG_DAILY_REPORT_ID=\$AIRFLOW_DAG_DAILY_REPORT_ID && echo AIRFLOW_API_USERNAME=\$AIRFLOW_API_USERNAME"
$COMPOSE logs --tail=150 backend
$COMPOSE logs --tail=150 airflow-webserver
```

### 9-6. 누락 스캔은 돌았는데 생성이 안 되는 경우
```bash
$COMPOSE exec backend bash -lc "echo AIRFLOW_DAG_REPORT_GENERATE_ID=\$AIRFLOW_DAG_REPORT_GENERATE_ID && echo REPORT_MISSING_SCAN_DAYS=\$REPORT_MISSING_SCAN_DAYS"
$COMPOSE exec airflow-webserver bash -lc "echo AIRFLOW_DAG_REPORT_GENERATE_ID=\$AIRFLOW_DAG_REPORT_GENERATE_ID && echo REPORT_MISSING_SCAN_DAYS=\$REPORT_MISSING_SCAN_DAYS"
$COMPOSE logs --tail=200 airflow-webserver | grep -E \"report_missing_scan_dag|report_generate_dag|trigger_failed\"
```
