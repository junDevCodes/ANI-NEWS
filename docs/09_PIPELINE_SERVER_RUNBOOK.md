# 09. Pipeline 서버 환경 Runbook

## 0. 목적
- 배포 서버에서 파이프라인 전체 동작을 운영 경로로 점검한다.
- 검증 범위:
  - `Kafka -> Consumer(PG/ES/HDFS) -> Spark Daily Report -> Embedding -> ES 검색`
- 로컬 Docker 전용 문서는 `docs/07_PIPELINE_TEST100_RUNBOOK.md`를 사용한다.

## 1. 사전 조건
- 서버에 배포 코드가 최신 상태로 반영되어 있어야 한다.
- 실행 권한:
  - `docker`, `docker compose`
  - DB 조회 가능한 권한(`psql`)
- 테스트 파일:
  - `test_100.csv`

필수 환경 변수:
```env
GEMINI_API_KEY=
GEMINI_MODEL=gemini-2.5-flash
GMS_KEY=
GMS_OPENAI_BASE_URL=https://gms.ssafy.io/gmsapi/api.openai.com/v1
GMS_EMBEDDING_MODEL=text-embedding-3-small
GMS_EMBEDDING_DIMENSIONS=1536
```

## 2. 서버 접속/공통 변수
```bash
ssh <USER>@<SERVER_HOST>

export APP_HOME=<DEPLOY_PATH>
cd "$APP_HOME"

export COMPOSE="docker compose --profile core --profile pipeline"
export TOPIC="news_test100_srv_$(date +%Y%m%d%H%M%S)"
export GROUP_ID="test100-srv-$(date +%Y%m%d%H%M%S)"
```

## 3. 서비스 상태 점검
```bash
$COMPOSE ps
docker ps --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"

curl -sf "http://127.0.0.1:9200/_cluster/health?pretty"
$COMPOSE exec -T postgres psql -U ssafy -d custom_news -c "SELECT 1;"
$COMPOSE exec -T hdfs-namenode hdfs dfs -ls /
```

## 4. 마이그레이션 + 카테고리 마스터 확인 (필수)
```bash
$COMPOSE exec -T backend bash -lc "cd /app && python manage.py migrate"

$COMPOSE exec -T postgres psql -U ssafy -d custom_news -c \
  "SELECT COUNT(*) AS categories, COUNT(DISTINCT code) AS distinct_code FROM mynews_category;"
```

성공 기준:
- `categories >= 18`
- `distinct_code >= 18`

## 5. `test_100.csv` 업로드
로컬에서 서버로 업로드:
```bash
scp ./dataset/test_100.csv <USER>@<SERVER_HOST>:$APP_HOME/data-pipeline/datasets/test_100.csv
```

서버에서 확인:
```bash
ls -l "$APP_HOME/data-pipeline/datasets/test_100.csv"
```

## 6. Kafka + Producer + Consumer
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

## 7. 저장 결과 검증

### 7-1. PostgreSQL
```bash
$COMPOSE exec -T postgres psql -U ssafy -d custom_news -c \
  "SELECT COUNT(*) total, COUNT(DISTINCT url) uniq_url FROM mynews_article WHERE write_date::date = '2025-10-10';"

$COMPOSE exec -T postgres psql -U ssafy -d custom_news -c \
  "SELECT COUNT(*) AS null_category FROM mynews_article WHERE write_date::date = '2025-10-10' AND category_id IS NULL;"
```

### 7-2. Elasticsearch
```bash
curl -s "http://127.0.0.1:9200/news/_count?pretty"
curl -s "http://127.0.0.1:9200/news/_search?size=5&sort=write_date:desc&pretty"
curl -s "http://127.0.0.1:9200/news/_search?q=category_name:economy&size=3&pretty"
```

### 7-3. HDFS
```bash
$COMPOSE exec -T hdfs-namenode hdfs dfs -count /user/news/realtime
$COMPOSE exec -T hdfs-namenode hdfs dfs -ls /user/news/realtime | grep 20251010_ | wc -l
```

## 8. Spark 일일 리포트
```bash
$COMPOSE exec airflow-webserver bash -lc \
  "cd /opt/airflow/data-pipeline && \
   python batch/spark_daily_report.py --date 2025-10-10 --use-spark --dry-run"
```

## 9. 임베딩 + ES 동기화 + 검색
```bash
# GMS smoke
$COMPOSE exec backend bash -lc \
  'python -c "import os,openai; c=openai.OpenAI(api_key=os.getenv(\"GMS_KEY\"), base_url=os.getenv(\"GMS_OPENAI_BASE_URL\")); r=c.embeddings.create(model=os.getenv(\"GMS_EMBEDDING_MODEL\"), input=\"smoke test\", dimensions=int(os.getenv(\"GMS_EMBEDDING_DIMENSIONS\",\"1536\"))); print(len(r.data[0].embedding))"'

# embedding backfill
$COMPOSE exec backend bash -lc \
  "cd /app && python manage.py generate_embeddings --batch-size 200 --until-empty --max-rounds 500"

# ES 동기화
$COMPOSE exec backend bash -lc \
  "cd /app && python manage.py sync_elasticsearch --full --batch-size 200"

# hybrid search smoke
$COMPOSE exec backend bash -lc \
  "cd /app && python manage.py shell -c \"from chat.services.hybrid_search import HybridSearchService; s=HybridSearchService(); rs=s.search(['경제','뉴스'], category='economy', limit=5, enable_vector=True); print('count=', len(rs)); print([(r.id, r.text_score, r.vector_score, r.rrf_score) for r in rs[:3]])\""
```

## 10. null category 복구 절차 (이미 적재된 데이터가 문제일 때)
증상:
- `null_category`가 높고
- ES `category_name:economy`가 0건

조치:
```bash
# 1) migrate 재확인
$COMPOSE exec -T backend bash -lc "cd /app && python manage.py migrate articles"

# 2) 동일 데이터 재수집 (중복 URL이어도 category/source 백필)
TOPIC_FIX="news_test100_srv_fix_$(date +%Y%m%d%H%M%S)"
GROUP_FIX="test100-srv-fix-$(date +%Y%m%d%H%M%S)"

$COMPOSE exec kafka kafka-topics --bootstrap-server kafka:29092 --create --if-not-exists --topic "$TOPIC_FIX" --partitions 1 --replication-factor 1
$COMPOSE exec airflow-webserver bash -lc "cd /opt/airflow/data-pipeline && KAFKA_TOPIC_NEWS=$TOPIC_FIX python producer/dataset_loader.py datasets/test_100.csv"
$COMPOSE exec airflow-webserver bash -lc "cd /opt/airflow/data-pipeline && KAFKA_TOPIC_NEWS=$TOPIC_FIX python consumer/news_consumer.py --max-messages 100 --group-id $GROUP_FIX"

# 3) ES 전체 동기화
$COMPOSE exec backend bash -lc "cd /app && python manage.py sync_elasticsearch --full --batch-size 200"
```

## 11. 운영 로그 점검
```bash
$COMPOSE logs --tail=150 backend
$COMPOSE logs --tail=150 airflow-webserver
$COMPOSE logs --tail=150 airflow-scheduler
$COMPOSE logs --tail=150 kafka
$COMPOSE logs --tail=150 hdfs-namenode
```

## 12. 최종 체크리스트
- Consumer 통계: `PG/ES/HDFS` 성공
- PG: `category_id IS NULL`가 0에 수렴
- ES: `category_name=economy` 결과 0 아님
- Spark 리포트 생성 정상
- 임베딩 `COUNT(embedding)` 증가
- Hybrid search `enable_vector=True` 결과 반환
