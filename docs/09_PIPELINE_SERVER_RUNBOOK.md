# 09. Pipeline 서버 환경 테스트 Runbook

## 0) 목적
- 배포 서버에서 `Kafka -> Consumer(PG/ES/HDFS) -> Spark Report -> Embedding -> ES 검색`까지 운영 경로를 검증한다.
- `test_100.csv` 기준 통합 점검과, 런칭 전 백필 점검 명령을 함께 제공한다.

## 1) 사전 준비
- 서버 접속 계정/권한: `docker`, `docker compose`, `psql` 실행 가능
- 서버에 프로젝트 코드가 배포된 경로를 알고 있어야 함
- 서버 `.env`에 아래 키가 설정되어 있어야 함

```env
GEMINI_API_KEY=
GEMINI_MODEL=gemini-2.5-flash
GMS_KEY=
GMS_OPENAI_BASE_URL=https://gms.ssafy.io/gmsapi/api.openai.com/v1
GMS_EMBEDDING_MODEL=text-embedding-3-small
GMS_EMBEDDING_DIMENSIONS=1536
```

## 2) 서버 접속 + 공통 변수
```bash
ssh <USER>@<SERVER_HOST>

export APP_HOME=<배포_프로젝트_경로>
cd "$APP_HOME"

export COMPOSE="docker compose --profile core --profile pipeline"
export TOPIC="news_test100_srv_$(date +%Y%m%d%H%M%S)"
export GROUP_ID="test100-srv-$(date +%Y%m%d%H%M%S)"
```

## 3) 기동 상태 점검
```bash
$COMPOSE ps
docker ps --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"

curl -sf "http://127.0.0.1:9200/_cluster/health?pretty"
$COMPOSE exec -T postgres bash -lc 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT 1;"'
$COMPOSE exec -T hdfs-namenode hdfs dfs -ls /
```

성공 기준:
- 핵심 컨테이너(`postgres`, `elasticsearch`, `kafka`, `hdfs-namenode`, `airflow-*`, `backend`)가 `Up`
- ES health, PG query, HDFS CLI 정상 응답

## 4) 서버에 `test_100.csv` 준비

로컬에서 서버로 업로드:
```bash
scp ./dataset/test_100.csv <USER>@<SERVER_HOST>:$APP_HOME/data-pipeline/datasets/test_100.csv
```

서버에서 확인:
```bash
ls -l "$APP_HOME/data-pipeline/datasets/test_100.csv"
```

## 5) Kafka + Producer + Consumer (PG/ES/HDFS 동시 저장)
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

성공 기준:
- Consumer 통계에서 `PG 성공 > 0`, `ES 성공 > 0`, `HDFS 성공 = 100`
- `PG 실패`, `ES 실패`가 0에 수렴

## 6) 저장 검증 (PG / ES / HDFS)

### 6-1) PostgreSQL
```bash
$COMPOSE exec -T postgres bash -lc \
  'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT COUNT(*) total, COUNT(DISTINCT url) uniq_url FROM mynews_article WHERE write_date::date = '\''2025-10-10'\'';"'

$COMPOSE exec -T postgres bash -lc \
  'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT COUNT(*) AS null_category FROM mynews_article WHERE write_date::date = '\''2025-10-10'\'' AND category_id IS NULL;"'

$COMPOSE exec -T postgres bash -lc \
  'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT s.name, s.domain, COUNT(*) cnt FROM mynews_article a LEFT JOIN mynews_source s ON a.source_id=s.id WHERE a.write_date::date = '\''2025-10-10'\'' GROUP BY s.name, s.domain ORDER BY cnt DESC LIMIT 20;"'
```

### 6-2) Elasticsearch
```bash
curl -s "http://127.0.0.1:9200/news/_count?pretty"
curl -s "http://127.0.0.1:9200/news/_search?size=5&sort=write_date:desc&pretty"
curl -s "http://127.0.0.1:9200/news/_search?q=category_name:economy&size=3&pretty"
curl -s "http://127.0.0.1:9200/news/_mapping?pretty" | grep -n "category_label"
```

### 6-3) HDFS
```bash
$COMPOSE exec -T hdfs-namenode hdfs dfs -count /user/news/realtime
$COMPOSE exec -T hdfs-namenode hdfs dfs -ls /user/news/realtime | grep 20251010_ | wc -l
$COMPOSE exec -T hdfs-namenode hdfs dfs -ls /user/news/realtime | grep 20251010_ | head -n 20
```

## 7) Spark 일일 리포트 검증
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

## 8) 임베딩 + 벡터 검색(kNN) 검증

### 8-1) GMS 스모크
```bash
$COMPOSE exec backend bash -lc \
  'python -c "import os,openai; c=openai.OpenAI(api_key=os.getenv(\"GMS_KEY\"), base_url=os.getenv(\"GMS_OPENAI_BASE_URL\")); r=c.embeddings.create(model=os.getenv(\"GMS_EMBEDDING_MODEL\"), input=\"smoke test\", dimensions=int(os.getenv(\"GMS_EMBEDDING_DIMENSIONS\",\"1536\"))); print(len(r.data[0].embedding))"'
```

### 8-2) 임베딩 생성
```bash
$COMPOSE exec backend bash -lc \
  "cd /app && python manage.py generate_embeddings --batch-size 200 --until-empty --max-rounds 500"

$COMPOSE exec -T postgres bash -lc \
  'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT COUNT(*) total, COUNT(embedding) embedded FROM mynews_article;"'
```

### 8-3) ES 재동기화(embedding 반영)
```bash
$COMPOSE exec backend bash -lc \
  "cd /app && python manage.py sync_elasticsearch --full --batch-size 200"
```

### 8-4) 하이브리드 검색 경로 확인
```bash
$COMPOSE exec backend bash -lc \
  "cd /app && python manage.py shell -c \"from chat.services.hybrid_search import HybridSearchService; s=HybridSearchService(); rs=s.search(['경제','뉴스'], category='economy', limit=5, enable_vector=True); print('count=', len(rs)); print([(r.id, r.text_score, r.vector_score, r.rrf_score) for r in rs[:3]])\""
```

성공 기준:
- `embedded` 건수가 증가
- 검색 결과 `count > 0`
- 결과 항목에서 `vector_score > 0`인 항목이 관찰됨

## 9) 카테고리/Source 정합성 점검 SQL
```bash
$COMPOSE exec -T postgres bash -lc \
  'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT c.code, c.name, COUNT(a.id) cnt FROM mynews_category c LEFT JOIN mynews_article a ON a.category_id=c.id GROUP BY c.code,c.name ORDER BY cnt DESC;"'

$COMPOSE exec -T postgres bash -lc \
  'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT name, domain, COUNT(*) FROM mynews_source GROUP BY name,domain ORDER BY COUNT(*) DESC, name;"'
```

## 10) 운영 로그 확인
```bash
$COMPOSE logs --tail=150 airflow-webserver
$COMPOSE logs --tail=150 airflow-scheduler
$COMPOSE logs --tail=150 backend
$COMPOSE logs --tail=150 kafka
$COMPOSE logs --tail=150 hdfs-namenode
```

## 11) 트러블슈팅

### PG 연결 오류 (`localhost:5432`)
```bash
$COMPOSE exec airflow-webserver bash -lc "echo DB_HOST=$DB_HOST DB_PORT=$DB_PORT DB_NAME=$DB_NAME DB_USERNAME=$DB_USERNAME"
$COMPOSE up -d --force-recreate airflow-webserver airflow-scheduler airflow-worker
```

### ES 날짜/매핑 오류
```bash
curl -s -X DELETE "http://127.0.0.1:9200/news"
$COMPOSE run --rm es-init
$COMPOSE exec backend bash -lc "cd /app && python manage.py sync_elasticsearch --full --batch-size 200"
```

### GMS 임베딩 오류
```bash
$COMPOSE exec backend bash -lc 'python -c "import os; print(os.getenv(\"GMS_OPENAI_BASE_URL\")); print(os.getenv(\"GMS_EMBEDDING_MODEL\")); print(bool(os.getenv(\"GMS_KEY\")))"'
$COMPOSE up -d --force-recreate backend airflow-webserver airflow-scheduler airflow-worker
```

## 12) 최종 체크리스트
- Consumer: `PG/ES/HDFS` 3개 저장 성공
- PG: `category_id IS NULL` 0건
- ES: `category_name=economy` 검색 0건 아님
- Spark: 리포트 생성 + `analysis_engine` 확인
- Embedding: `COUNT(embedding)` 증가
- Hybrid search: `enable_vector=True`에서 결과 반환
