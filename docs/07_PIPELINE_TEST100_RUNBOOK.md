# 07. Pipeline `test_100.csv` 실행 Runbook (Local Docker)

## 0) 목적
- 이 문서는 **로컬 Docker 환경 전용** 실행 절차다.
- `dataset/test_100.csv` 기준으로 `Kafka -> Consumer(PG/ES/HDFS) -> Spark Report -> pgvector`까지 E2E 검증한다.
- 런칭 전에는 같은 문서에서 전체 임베딩 백필(`--until-empty`)까지 수행한다.

서버(배포) 환경 점검/검증 명령어는 아래 문서 사용:
- `docs/09_PIPELINE_SERVER_RUNBOOK.md`

## 1) 사전 준비
- 환경: Windows + Git Bash
- 프로젝트 루트: `~/Desktop/S14P11M104`
- 테스트 날짜: `2025-10-10`

```bash
cd ~/Desktop/S14P11M104
COMPOSE="docker compose --profile core --profile pipeline"
ES_INDEX="news"
TOPIC="news_test100_$(date +%Y%m%d%H%M%S)"
GROUP_ID="test100-full-$(date +%Y%m%d%H%M%S)"
```

## 2) `.env` 필수값 확인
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

삭제/미사용:
- `LLM_PROVIDER`
- `OPENAI_API_KEY`
- `OPENAI_MODEL`
- `OPENAI_BASE_URL`

## 3) 전체 초기화/기동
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
$COMPOSE ps -a
```

성공 기준:
- `postgres`, `elasticsearch`, `kafka`, `hdfs-namenode`가 `Up`
- `airflow-init`가 `Exited (0)`

## 4) Airflow 계정 생성/접속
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
- Airflow: `http://localhost:8181`

## 5) 데이터셋 준비
```bash
mkdir -p data-pipeline/datasets
cp dataset/test_100.csv data-pipeline/datasets/test_100.csv
ls -l data-pipeline/datasets/test_100.csv
```

## 6) Kafka + Producer + Consumer 실행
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
  "echo DB_HOST=$DB_HOST DB_PORT=$DB_PORT DB_NAME=$DB_NAME DB_USERNAME=$DB_USERNAME"

$COMPOSE exec airflow-webserver bash -lc \
  "cd /opt/airflow/data-pipeline && \
   KAFKA_TOPIC_NEWS=$TOPIC python consumer/news_consumer.py --max-messages 100 --group-id $GROUP_ID"
```

성공 기준:
- Producer: `처리 수 100 / 성공 100`
- Consumer: `PG 성공 > 0`, `ES 성공 > 0`, `HDFS 성공 = 100`

## 7) 저장 확인 (HDFS / PG / ES)

### 7-1) HDFS
```bash
MSYS_NO_PATHCONV=1 $COMPOSE exec -T hdfs-namenode hdfs dfs -count /user/news/realtime
MSYS_NO_PATHCONV=1 $COMPOSE exec -T hdfs-namenode hdfs dfs -ls /user/news/realtime | grep 20251010_ | wc -l
MSYS_NO_PATHCONV=1 $COMPOSE exec -T hdfs-namenode hdfs dfs -ls /user/news/realtime | grep 20251010_ | head -n 20
```

웹 확인:
- `http://localhost:9870/explorer.html#/user/news/realtime`

### 7-2) PostgreSQL
```bash
$COMPOSE exec -T postgres bash -lc \
  'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT COUNT(*) total, COUNT(DISTINCT url) uniq_url FROM mynews_article WHERE write_date::date = '\''2025-10-10'\'';"'
```

### 7-3) Elasticsearch
```bash
curl -s "http://localhost:9200/${ES_INDEX}/_count?pretty"
curl -s "http://localhost:9200/${ES_INDEX}/_search?size=5&sort=write_date:desc&pretty"
curl -s "http://localhost:9200/${ES_INDEX}/_mapping?pretty" | grep -n "strict_date_optional_time"
```

웹 확인:
- ES API: `http://localhost:9200`
- Kibana: `http://localhost:5601/kibana` (안 되면 `http://localhost:5601`)

## 8) Spark 일일 리포트 실행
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

## 9) 임베딩 실행 (GMS)

### 9-1) 런타임 / GMS 스모크 테스트
```bash
$COMPOSE exec backend bash -lc \
  "python -c 'import openai, httpx; print(\"openai\", openai.__version__); print(\"httpx\", httpx.__version__)'"

$COMPOSE exec backend bash -lc \
  "echo GMS_OPENAI_BASE_URL=$GMS_OPENAI_BASE_URL && \
   [ -n \"$GMS_KEY\" ] && echo GMS_KEY_SET=true || echo GMS_KEY_SET=false"

$COMPOSE exec backend bash -lc \
  'python -c "import os,openai; c=openai.OpenAI(api_key=os.getenv(\"GMS_KEY\"), base_url=os.getenv(\"GMS_OPENAI_BASE_URL\")); r=c.embeddings.create(model=os.getenv(\"GMS_EMBEDDING_MODEL\"), input=\"smoke test\", dimensions=int(os.getenv(\"GMS_EMBEDDING_DIMENSIONS\",\"1536\"))); print(len(r.data[0].embedding))"'
```

성공 기준:
- `GMS_KEY_SET=true`
- 마지막 출력 `1536`

### 9-2) 테스트 실행(샘플)
```bash
$COMPOSE exec backend bash -lc \
  "cd /app && python manage.py generate_embeddings --dry-run --batch-size 50"

$COMPOSE exec backend bash -lc \
  "cd /app && python manage.py generate_embeddings --batch-size 50"
```

### 9-3) 런칭용 전체 실행(미임베딩 0건까지)
```bash
$COMPOSE exec backend bash -lc \
  "cd /app && python manage.py generate_embeddings --batch-size 200 --until-empty"
```

옵션(안전 제한):
```bash
$COMPOSE exec backend bash -lc \
  "cd /app && python manage.py generate_embeddings --batch-size 200 --until-empty --max-rounds 500"
```

### 9-4) pgvector 결과 확인
```bash
$COMPOSE exec -T postgres bash -lc \
  'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT extname FROM pg_extension WHERE extname = '\''vector'\'';"'

$COMPOSE exec -T postgres bash -lc \
  'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT COUNT(*) total, COUNT(embedding) embedded FROM mynews_article;"'

$COMPOSE exec -T postgres bash -lc \
  'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT id, vector_dims(embedding) AS dims FROM mynews_article WHERE embedding IS NOT NULL LIMIT 5;"'
```

성공 기준:
- `vector` extension 존재
- `embedded > 0`
- `dims = 1536`

## 10) 코드 테스트 명령 (변경분 검증)
```bash
python -m py_compile \
  backend/common/management/commands/generate_embeddings.py \
  data-pipeline/batch/embedding_service.py \
  data-pipeline/dags/embedding_update_dag.py

cd data-pipeline
python -m unittest batch.tests.test_embedding_service dags.tests.test_dag_definitions
cd ..
```

## 11) 자주 나는 오류

### `Apache Airflow is not at this location`
```bash
$COMPOSE run --rm airflow-init
$COMPOSE up -d airflow-webserver airflow-scheduler airflow-worker
$COMPOSE logs --tail=120 airflow-webserver
```

### `No FileSystem for scheme "C"`
```bash
MSYS_NO_PATHCONV=1 $COMPOSE exec -T hdfs-namenode hdfs dfs -ls /user/news/realtime
```

### `docker cp` 경로 실패
```bash
docker cp ./dataset/test_100.csv ani-airflow-webserver:/opt/airflow/data-pipeline/datasets/test_100.csv
```

### PG가 `localhost:5432`로 붙음
```bash
$COMPOSE up -d --force-recreate airflow-webserver airflow-scheduler airflow-worker
$COMPOSE exec airflow-webserver bash -lc "echo DB_HOST=$DB_HOST DB_PORT=$DB_PORT DB_NAME=$DB_NAME DB_USERNAME=$DB_USERNAME"
```

### ES `failed to parse field [write_date]`
```bash
curl -s -X DELETE "http://localhost:9200/news"
$COMPOSE run --rm es-init
curl -s "http://localhost:9200/news/_mapping?pretty" | grep -n "strict_date_optional_time"
```

### GMS `Model not found in request for domain api.openai.com`
```bash
$COMPOSE up -d --force-recreate backend airflow-webserver airflow-scheduler airflow-worker
$COMPOSE exec backend bash -lc \
  'python -c "import os; print(os.getenv(\"GMS_OPENAI_BASE_URL\")); print(os.getenv(\"GMS_EMBEDDING_MODEL\")); print(bool(os.getenv(\"GMS_KEY\")))"'
```
