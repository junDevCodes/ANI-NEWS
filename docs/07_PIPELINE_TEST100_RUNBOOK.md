# 07. Pipeline `test_100.csv` 실행 Runbook

## 0. 목적
- `dataset/test_100.csv` 기준으로 초기화부터 `Kafka -> Consumer(PG/ES/HDFS) -> Spark 리포트 -> pgvector 임베딩`까지 한 번에 검증한다.
- 현재 기준:
1. 챗봇 LLM은 `Gemini` 전용
2. 임베딩은 `GMS OpenAI-compatible` 전용
3. 기본 저장 경로는 `PG + ES + HDFS` 동시 저장

## 1. 사전 조건
- 환경: Windows + Git Bash
- 프로젝트 루트: `~/Desktop/S14P11M104`
- 테스트 날짜: `2025-10-10`
- 테스트 데이터: `dataset/test_100.csv`

```bash
cd ~/Desktop/S14P11M104
COMPOSE="docker compose --profile core --profile pipeline"
ES_INDEX="news"
TOPIC="news_test100_$(date +%Y%m%d%H%M%S)"
GROUP_ID="test100-full-$(date +%Y%m%d%H%M%S)"
```

## 2. `.env` 확인
아래 키가 비어 있지 않아야 한다.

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

삭제 대상(더 이상 사용 안 함):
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
$COMPOSE ps -a
```

성공 기준:
- `postgres`, `elasticsearch`, `kafka`, `hdfs-namenode`가 `Up`
- `airflow-init`가 `Exited (0)`
- `airflow-webserver`, `airflow-scheduler`, `airflow-worker`가 `Up`

## 4. Airflow 계정 생성/접속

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

확인 위치:
- Airflow: `http://localhost:8181`

## 5. 데이터셋 준비

```bash
mkdir -p data-pipeline/datasets
cp dataset/test_100.csv data-pipeline/datasets/test_100.csv
ls -l data-pipeline/datasets/test_100.csv
```

## 6. Kafka 토픽 생성 + Producer 실행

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
```

성공 기준:
- Producer 로그에 `처리 수: 100, 성공(콜백): 100`

## 7. Consumer 실행 (PG/ES/HDFS 동시 저장)

```bash
$COMPOSE exec airflow-webserver bash -lc \
  "echo DB_HOST=$DB_HOST DB_PORT=$DB_PORT DB_NAME=$DB_NAME DB_USERNAME=$DB_USERNAME"

$COMPOSE exec airflow-webserver bash -lc \
  "cd /opt/airflow/data-pipeline && \
   KAFKA_TOPIC_NEWS=$TOPIC python consumer/news_consumer.py --max-messages 100 --group-id $GROUP_ID"
```

성공 기준(`Consumer 처리 통계`):
- `전체 소비: 100건`
- `PG 성공 > 0`
- `ES 성공 > 0`
- `HDFS 성공: 100`

## 8. HDFS 확인 (웹/CLI)

```bash
MSYS_NO_PATHCONV=1 $COMPOSE exec -T hdfs-namenode hdfs dfs -count /user/news/realtime
MSYS_NO_PATHCONV=1 $COMPOSE exec -T hdfs-namenode hdfs dfs -ls /user/news/realtime | grep 20251010_ | wc -l
MSYS_NO_PATHCONV=1 $COMPOSE exec -T hdfs-namenode hdfs dfs -ls /user/news/realtime | grep 20251010_ | head -n 20
```

확인 위치:
- HDFS Explorer: `http://localhost:9870/explorer.html#/user/news/realtime`

파일명 규칙:
- `YYYYMMDD_{slug_title}_{file_id}.json`

## 9. Spark 일일 리포트 실행/확인

```bash
$COMPOSE exec airflow-webserver bash -lc \
  "cd /opt/airflow/data-pipeline && \
   python batch/spark_daily_report.py --date 2025-10-10 --use-spark --dry-run"

$COMPOSE exec airflow-webserver bash -lc \
  "cd /opt/airflow/data-pipeline && \
   python batch/spark_daily_report.py --date 2025-10-10 --use-spark --output-dir /opt/airflow/data-pipeline/batch/daily_reports"
```

확인 위치:
- 결과 파일: `data-pipeline/batch/daily_reports/report_2025-10-10.json`

## 10. PostgreSQL / Elasticsearch 확인

```bash
$COMPOSE exec -T postgres bash -lc \
  'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT COUNT(*) total, COUNT(DISTINCT url) uniq_url FROM mynews_article WHERE write_date::date = '\''2025-10-10'\'';"'

$COMPOSE exec -T postgres bash -lc \
  'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT id, left(title, 50) AS title, write_date FROM mynews_article ORDER BY id DESC LIMIT 10;"'

curl -s "http://localhost:9200/${ES_INDEX}/_count?pretty"
curl -s "http://localhost:9200/${ES_INDEX}/_search?size=5&sort=write_date:desc&pretty"
curl -s "http://localhost:9200/${ES_INDEX}/_mapping?pretty" | grep -n "strict_date_optional_time"
```

확인 위치:
- Elasticsearch API: `http://localhost:9200`
- Kibana: `http://localhost:5601/kibana` (안 되면 `http://localhost:5601`)

## 11. pgvector 임베딩 생성/검증 (GMS)

### 11.1 런타임 설정 및 GMS 스모크 테스트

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
- 마지막 출력이 `1536`

### 11.2 임베딩 실행
현재 코드 기준으로 내부 API 호출은 안전 청크(5개)로 처리되며, 배치 실패 시 단건 폴백을 수행한다.

```bash
$COMPOSE exec backend bash -lc \
  "cd /app && python manage.py generate_embeddings --dry-run --batch-size 50"

$COMPOSE exec backend bash -lc \
  "cd /app && python manage.py generate_embeddings --batch-size 50"
```

필요 시(네트워크 상황 불안정) 보수적으로 반복 실행:

```bash
for i in $(seq 1 30); do
  echo "[run $i]"
  $COMPOSE exec backend bash -lc "cd /app && python manage.py generate_embeddings --batch-size 5" || break
done
```

### 11.3 DB 검증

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

## 12. 자주 나는 오류와 수정 명령

### 12.1 `Apache Airflow is not at this location`
원인: Airflow 초기화 미완료 또는 webserver 미기동

```bash
$COMPOSE run --rm airflow-init
$COMPOSE up -d airflow-webserver airflow-scheduler airflow-worker
$COMPOSE logs --tail=120 airflow-webserver
```

### 12.2 `No FileSystem for scheme "C"`
원인: Git Bash 경로 자동 변환

```bash
MSYS_NO_PATHCONV=1 $COMPOSE exec -T hdfs-namenode hdfs dfs -ls /user/news/realtime
```

### 12.3 `docker cp` 경로 실패
원인: 상대경로 오타 또는 백슬래시 사용

```bash
docker cp ./dataset/test_100.csv ani-airflow-webserver:/opt/airflow/data-pipeline/datasets/test_100.csv
```

### 12.4 PG가 `localhost:5432`로 붙는 경우
원인: Airflow 컨테이너 재생성 없이 구 env 사용

```bash
$COMPOSE up -d --force-recreate airflow-webserver airflow-scheduler airflow-worker
$COMPOSE exec airflow-webserver bash -lc "echo DB_HOST=$DB_HOST DB_PORT=$DB_PORT DB_NAME=$DB_NAME DB_USERNAME=$DB_USERNAME"
```

### 12.5 ES `failed to parse field [write_date]`
원인: 구 인덱스 매핑 유지

```bash
curl -s -X DELETE "http://localhost:9200/news"
$COMPOSE run --rm es-init
curl -s "http://localhost:9200/news/_mapping?pretty" | grep -n "strict_date_optional_time"
```

### 12.6 GMS `Model not found in request for domain api.openai.com`
원인: `GMS_*` env 미반영, 잘못된 base_url/model, 또는 컨테이너 미재생성

```bash
$COMPOSE up -d --force-recreate backend airflow-webserver airflow-scheduler airflow-worker
$COMPOSE exec backend bash -lc \
  'python -c "import os; print(os.getenv(\"GMS_OPENAI_BASE_URL\")); print(os.getenv(\"GMS_EMBEDDING_MODEL\")); print(bool(os.getenv(\"GMS_KEY\")))"'
```

## 13. 최종 체크리스트
- [ ] Airflow 접속 가능 (`http://localhost:8181`)
- [ ] Producer 100건 전송 완료
- [ ] Consumer에서 PG/ES/HDFS 성공 확인
- [ ] HDFS `20251010_` 파일 수 확인
- [ ] Spark 리포트 생성 확인
- [ ] PostgreSQL 적재 건수 확인
- [ ] Elasticsearch `_count > 0`
- [ ] `COUNT(embedding)` 증가 및 `vector_dims=1536` 확인
