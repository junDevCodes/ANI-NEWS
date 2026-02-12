# 07. Pipeline `test_100.csv` Runbook (Local Docker)

## 0. 목적
- 이 문서는 로컬 Docker 환경에서 `test_100.csv`로 파이프라인 통합 검증을 수행하는 절차다.
- 검증 범위:
  - `Kafka -> Consumer(PG/ES/HDFS) -> Spark Daily Report -> pgvector Embedding`
- 이번 핫픽스 반영 사항:
  - 카테고리 마스터 자동 보장(`articles.0005_ensure_default_categories`)
  - 카테고리 누락 기사(`category_id IS NULL`) 재수집 백필 지원
  - ES `category_name` 코드 필터(`economy` 등) 검증

## 1. 사전 조건
- OS/셸: Windows + Git Bash
- 프로젝트 루트: `~/Desktop/S14P11M104`
- 테스트 데이터: `dataset/test_100.csv`
- 테스트 일자: `2025-10-10`

```bash
cd ~/Desktop/S14P11M104
COMPOSE="docker compose --profile core --profile pipeline"
TOPIC="news_test100_$(date +%Y%m%d%H%M%S)"
GROUP_ID="test100-full-$(date +%Y%m%d%H%M%S)"
```

## 2. `.env` 필수값
```env
# Chatbot (Gemini only)
GEMINI_API_KEY=
GEMINI_MODEL=gemini-2.5-flash
LLM_TIMEOUT_SECONDS=20

# Embedding (GMS OpenAI-compatible)
GMS_KEY=
GMS_OPENAI_BASE_URL=https://gms.ssafy.io/gmsapi/api.openai.com/v1
GMS_EMBEDDING_MODEL=text-embedding-3-small
GMS_EMBEDDING_DIMENSIONS=1536
```

아래 값은 사용하지 않는다.
- `LLM_PROVIDER`
- `OPENAI_API_KEY`
- `OPENAI_MODEL`
- `OPENAI_BASE_URL`

## 3. 전체 초기화/기동
```bash
$COMPOSE down -v --remove-orphans

$COMPOSE build backend airflow-webserver airflow-scheduler airflow-worker
$COMPOSE up -d

$COMPOSE run --rm airflow-init
$COMPOSE run --rm hdfs-init
$COMPOSE run --rm kafka-init
$COMPOSE run --rm es-init

$COMPOSE up -d airflow-webserver airflow-scheduler airflow-worker
$COMPOSE ps
```

## 4. DB 마이그레이션 + 카테고리 마스터 확인 (핫픽스 필수)
```bash
$COMPOSE exec -T backend bash -lc "cd /app && python manage.py migrate"

$COMPOSE exec -T postgres psql -U ssafy -d custom_news -c \
  "SELECT COUNT(*) AS categories, COUNT(DISTINCT code) AS distinct_code FROM mynews_category;"
```

성공 기준:
- `categories >= 18`
- `distinct_code >= 18`

## 5. Airflow 계정 생성/접속
```bash
$COMPOSE exec airflow-scheduler airflow users list

$COMPOSE exec airflow-scheduler airflow users create \
  --username admin \
  --firstname Admin \
  --lastname User \
  --role Admin \
  --email admin@example.com \
  --password admin1234
```

접속:
- `http://localhost:8181`

## 6. 데이터셋 준비
```bash
mkdir -p data-pipeline/datasets
cp dataset/test_100.csv data-pipeline/datasets/test_100.csv
ls -l data-pipeline/datasets/test_100.csv
```

## 7. Kafka + Producer + Consumer 실행
```bash
$COMPOSE exec kafka kafka-topics \
  --bootstrap-server kafka:29092 \
  --create --if-not-exists \
  --topic "$TOPIC" \
  --partitions 1 \
  --replication-factor 1

$COMPOSE exec airflow-webserver bash -lc \
  "cd /opt/airflow/data-pipeline && \
   KAFKA_TOPIC_NEWS=$TOPIC python producer/dataset_loader.py datasets/test_100.csv"

$COMPOSE exec airflow-webserver bash -lc \
  "cd /opt/airflow/data-pipeline && \
   KAFKA_TOPIC_NEWS=$TOPIC python consumer/news_consumer.py --max-messages 100 --group-id $GROUP_ID"
```

## 8. 저장 결과 확인 (PG / ES / HDFS)

### 8-1. PostgreSQL
```bash
$COMPOSE exec -T postgres psql -U ssafy -d custom_news -c \
  "SELECT COUNT(*) total, COUNT(DISTINCT url) uniq_url FROM mynews_article WHERE write_date::date = '2025-10-10';"

$COMPOSE exec -T postgres psql -U ssafy -d custom_news -c \
  "SELECT COUNT(*) AS null_category FROM mynews_article WHERE write_date::date = '2025-10-10' AND category_id IS NULL;"
```

### 8-2. Elasticsearch
```bash
curl -s "http://localhost:9200/news/_count?pretty"
curl -s "http://localhost:9200/news/_search?size=5&sort=write_date:desc&pretty"
curl -s "http://localhost:9200/news/_search?q=category_name:economy&size=3&pretty"
```

### 8-3. HDFS
```bash
MSYS_NO_PATHCONV=1 $COMPOSE exec -T hdfs-namenode hdfs dfs -count /user/news/realtime
MSYS_NO_PATHCONV=1 $COMPOSE exec -T hdfs-namenode hdfs dfs -ls /user/news/realtime | grep 20251010_ | wc -l
```

웹 확인:
- HDFS Explorer: `http://localhost:9870/explorer.html#/user/news/realtime`

## 9. Spark 일일 리포트
```bash
$COMPOSE exec airflow-webserver bash -lc \
  "cd /opt/airflow/data-pipeline && \
   python batch/spark_daily_report.py --date 2025-10-10 --use-spark --dry-run"

$COMPOSE exec airflow-webserver bash -lc \
  "cd /opt/airflow/data-pipeline && \
   python batch/spark_daily_report.py --date 2025-10-10 --use-spark --output-dir /opt/airflow/data-pipeline/batch/daily_reports"
```

결과 파일:
- `data-pipeline/batch/daily_reports/report_2025-10-10.json`

## 10. 임베딩(GMS) 검증

### 10-1. GMS smoke test
```bash
$COMPOSE exec backend bash -lc \
  'python -c "import os,openai; c=openai.OpenAI(api_key=os.getenv(\"GMS_KEY\"), base_url=os.getenv(\"GMS_OPENAI_BASE_URL\")); r=c.embeddings.create(model=os.getenv(\"GMS_EMBEDDING_MODEL\"), input=\"smoke test\", dimensions=int(os.getenv(\"GMS_EMBEDDING_DIMENSIONS\",\"1536\"))); print(len(r.data[0].embedding))"'
```

성공 기준:
- 출력값 `1536`

### 10-2. 임베딩 백필
```bash
$COMPOSE exec backend bash -lc \
  "cd /app && python manage.py generate_embeddings --batch-size 200 --until-empty --max-rounds 500"

$COMPOSE exec -T postgres psql -U ssafy -d custom_news -c \
  "SELECT COUNT(*) total, COUNT(embedding) embedded FROM mynews_article;"
```

## 11. ES 재동기화 (embedding/category 반영)
```bash
$COMPOSE exec -T backend bash -lc \
  "cd /app && python manage.py es_index recreate"

$COMPOSE exec -T backend bash -lc \
  "cd /app && python manage.py sync_elasticsearch --full --batch-size 200"

curl -s "http://localhost:9200/news/_search?q=category_name:economy&size=3&pretty"
```

## 12. 핵심 테스트 명령 (코드 변경분)
```bash
python -m py_compile \
  data-pipeline/common/category_mapping.py \
  data-pipeline/common/message_schema.py \
  data-pipeline/consumer/storage/pg_storage.py \
  data-pipeline/consumer/storage/es_storage.py \
  backend/chat/services/hybrid_search.py \
  backend/common/management/commands/sync_elasticsearch.py \
  backend/common/management/commands/es_index.py \
  backend/articles/migrations/0004_normalize_category_and_source_codes.py \
  backend/articles/migrations/0005_ensure_default_categories.py

cd data-pipeline
python -m unittest \
  common.tests.test_category_mapping \
  common.tests.test_message_schema \
  consumer.tests.test_pg_storage \
  consumer.tests.test_es_storage \
  consumer.tests.test_news_consumer
cd ..

$COMPOSE exec backend bash -lc \
  "cd /app && python manage.py test \
   chat.tests.test_hybrid_search \
   common.tests.test_sync_elasticsearch \
   common.tests.test_es_mapping_contract"
```

## 13. 트러블슈팅

### 13-1. `null_category`가 계속 크게 나오는 경우
원인:
- 과거 적재 시점에 카테고리 마스터가 비어 있었던 데이터

조치:
```bash
$COMPOSE exec -T backend bash -lc "cd /app && python manage.py migrate articles"

# 동일 데이터 재수집(중복 URL이어도 category/source 백필)
TOPIC="news_test100_refill_$(date +%Y%m%d%H%M%S)"
GROUP_ID="test100-refill-$(date +%Y%m%d%H%M%S)"

$COMPOSE exec kafka kafka-topics --bootstrap-server kafka:29092 --create --if-not-exists --topic "$TOPIC" --partitions 1 --replication-factor 1
$COMPOSE exec airflow-webserver bash -lc "cd /opt/airflow/data-pipeline && KAFKA_TOPIC_NEWS=$TOPIC python producer/dataset_loader.py datasets/test_100.csv"
$COMPOSE exec airflow-webserver bash -lc "cd /opt/airflow/data-pipeline && KAFKA_TOPIC_NEWS=$TOPIC python consumer/news_consumer.py --max-messages 100 --group-id $GROUP_ID"
```

### 13-2. `No FileSystem for scheme "C"`
```bash
MSYS_NO_PATHCONV=1 $COMPOSE exec -T hdfs-namenode hdfs dfs -ls /user/news/realtime
```

### 13-3. Airflow 접속 오류 (`Apache Airflow is not at this location`)
```bash
$COMPOSE run --rm airflow-init
$COMPOSE up -d airflow-webserver airflow-scheduler airflow-worker
$COMPOSE logs --tail=120 airflow-webserver
```

### 13-4. ES 날짜 파싱 오류
```bash
curl -s -X DELETE "http://localhost:9200/news"
$COMPOSE run --rm es-init
$COMPOSE exec -T backend bash -lc "cd /app && python manage.py sync_elasticsearch --full --batch-size 200"
```

## 14. 최종 체크리스트
- Consumer 통계에서 `PG/ES/HDFS` 모두 성공
- PG `null_category = 0` (또는 재수집 후 0에 수렴)
- ES `category_name:economy` 검색 결과가 0이 아님
- Spark 리포트 생성됨 (`analysis_engine` 확인)
- `COUNT(embedding)` 증가, `vector_dims(embedding)=1536`
