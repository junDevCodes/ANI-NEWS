# 09. PIPELINE 서버 실행 Runbook

## 0. 목적
- 서버 환경에서 적재 파이프라인과 일일 리포트 API를 검증한다.
- 리포트 저장소는 DB(JSON)를 기준으로 확인한다.
- 최신 변경사항(키워드 하이브리드 토크나이저, Google 관리자 자동 승격)을 운영 기준으로 점검한다.

## 1. 기본 변수
```bash
cd /srv/S14P11M104
COMPOSE="docker compose --profile core --profile pipeline"
```

## 2. 서비스 상태 확인
```bash
$COMPOSE ps
$COMPOSE logs --tail=100 backend
$COMPOSE logs --tail=100 airflow-webserver
```

```bash
$COMPOSE exec backend bash -lc "cd /app && python manage.py migrate"
```

## 3. 데이터셋 적재
```bash
TOPIC="news_test100_srv_$(date +%Y%m%d%H%M%S)"
GROUP_ID="test100-srv-$(date +%Y%m%d%H%M%S)"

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

## 4. 저장소 검증

### 4-1. PostgreSQL
```bash
$COMPOSE exec -T postgres bash -lc \
  'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT COUNT(*) total, COUNT(DISTINCT url) uniq_url FROM mynews_article WHERE write_date::date = '\''2025-10-10'\'';"'
```

### 4-2. Elasticsearch
```bash
curl -s "http://127.0.0.1:9200/news/_count?pretty"
curl -s "http://127.0.0.1:9200/news/_search?size=5&sort=write_date:desc&pretty"
```

### 4-3. HDFS
```bash
$COMPOSE exec -T hdfs-namenode hdfs dfs -count /user/news/realtime
$COMPOSE exec -T hdfs-namenode hdfs dfs -ls /user/news/realtime | grep 20251010_ | wc -l
```

## 5. Spark 일일 리포트 실행

### 5-1. 토크나이저 모드 확인
```bash
$COMPOSE exec airflow-webserver bash -lc \
  "echo REPORT_KEYWORD_TOKENIZER=\$REPORT_KEYWORD_TOKENIZER REPORT_KEYWORD_MIN_LEN=\$REPORT_KEYWORD_MIN_LEN"
```

### 5-2. dry-run
```bash
$COMPOSE exec airflow-webserver bash -lc \
  "cd /opt/airflow/data-pipeline && \
   python batch/spark_daily_report.py --date 2025-10-10 --use-spark --dry-run"
```

### 5-3. 실제 저장
```bash
$COMPOSE exec airflow-webserver bash -lc \
  "cd /opt/airflow/data-pipeline && \
   python batch/spark_daily_report.py --date 2025-10-10 --use-spark --output-dir /opt/airflow/data-pipeline/batch/daily_reports"
```

### 5-4. DB 저장 확인
```bash
$COMPOSE exec -T postgres bash -lc \
  'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT report_date, analysis_engine, total_articles, updated_at FROM mynews_daily_report_snapshot ORDER BY report_date DESC LIMIT 5;"'
```

### 5-5. JSON 파일 확인(선택)
```bash
$COMPOSE exec airflow-webserver bash -lc \
  "ls -lh /opt/airflow/data-pipeline/batch/daily_reports/report_2025-10-10.json"
```

## 6. 키워드 품질 검증

### 6-1. top/trend 분리 확인
```bash
$COMPOSE exec -T postgres bash -lc \
  'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT report_date, payload->'\''top_keywords'\'' AS top_keywords, payload->'\''trend_keywords'\'' AS trend_keywords FROM mynews_daily_report_snapshot WHERE report_date='\''2025-10-10'\'';"'
```

### 6-2. 조사 통합 확인 (`노벨평화상에` 제거)
```bash
$COMPOSE exec -T postgres bash -lc \
  "psql -U \"\$POSTGRES_USER\" -d \"\$POSTGRES_DB\" -c \"SELECT \
  EXISTS (SELECT 1 FROM mynews_daily_report_snapshot, jsonb_array_elements(payload->'top_keywords') elem WHERE report_date='2025-10-10' AND elem->>'keyword'='노벨평화상에') AS has_particle_top, \
  EXISTS (SELECT 1 FROM mynews_daily_report_snapshot, jsonb_array_elements(payload->'top_keywords') elem WHERE report_date='2025-10-10' AND elem->>'keyword'='노벨평화상') AS has_base_top;\""
```

성공 기준:
- `has_particle_top = f`
- `has_base_top = t`

## 7. Google 관리자 자동 승격 검증

### 7-1. backend 런타임 주입 확인
```bash
$COMPOSE exec backend bash -lc "echo GOOGLE_ADMIN_EMAILS=\$GOOGLE_ADMIN_EMAILS"
```

### 7-2. 환경변수 반영(필요 시 재생성)
```bash
$COMPOSE up -d --force-recreate backend
```

### 7-3. OAuth 재로그인 후 role 확인
```bash
$COMPOSE exec -T postgres bash -lc \
  "psql -U \"\$POSTGRES_USER\" -d \"\$POSTGRES_DB\" -c \"SELECT email, role FROM mynews_user WHERE email='ssafyaninews@gmail.com';\""
```

성공 기준:
- `ssafyaninews@gmail.com`의 `role = admin`

## 8. 관리자 일일 리포트 API 검증

### 8-1. 비동기 생성 API 연동 변수 확인
```bash
$COMPOSE exec backend bash -lc "echo AIRFLOW_API_URL=\$AIRFLOW_API_URL && \
 echo AIRFLOW_DAG_DAILY_REPORT_ID=\$AIRFLOW_DAG_DAILY_REPORT_ID && \
 echo AIRFLOW_API_USERNAME=\$AIRFLOW_API_USERNAME"
```

### 8-2. 미생성 날짜 비동기 생성 요청
```bash
ADMIN_TOKEN="<관리자_ACCESS_TOKEN>"
curl -s -X POST -H "Authorization: Bearer $ADMIN_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"date":"2025-10-10","use_db":true}' \
  "http://127.0.0.1:8000/api/v1/dashboard/admin/daily/generate"
```

성공 기준:
- 최초 요청 시 `202 Accepted` + `data.status="queued"`
- 같은 날짜 중복 요청 시 `200 OK` + `data.status="already_queued"`

### 8-3. 단일 날짜 조회
```bash
curl -s -H "Authorization: Bearer $ADMIN_TOKEN" \
  "http://127.0.0.1:8000/api/v1/dashboard/admin/daily?date=2025-10-10"
```

### 8-4. 프론트 병렬 요청 기준(date-1 / date / date+1)
```bash
curl -s -H "Authorization: Bearer $ADMIN_TOKEN" "http://127.0.0.1:8000/api/v1/dashboard/admin/daily?date=2025-10-09"
curl -s -H "Authorization: Bearer $ADMIN_TOKEN" "http://127.0.0.1:8000/api/v1/dashboard/admin/daily?date=2025-10-10"
curl -s -H "Authorization: Bearer $ADMIN_TOKEN" "http://127.0.0.1:8000/api/v1/dashboard/admin/daily?date=2025-10-11"
```

성공 기준:
- `success=true`
- `data.exists=true|false`
- 존재 날짜는 `data.report` JSON 반환

## 9. 선택 검증: GMS 임베딩 스모크 테스트
```bash
$COMPOSE exec backend bash -lc \
  'python -c "import os,openai; c=openai.OpenAI(api_key=os.getenv(\"GMS_KEY\"), base_url=os.getenv(\"GMS_OPENAI_BASE_URL\")); r=c.embeddings.create(model=os.getenv(\"GMS_EMBEDDING_MODEL\"), input=\"smoke test\", dimensions=int(os.getenv(\"GMS_EMBEDDING_DIMENSIONS\",\"1536\"))); print(len(r.data[0].embedding))"'
```

## 10. 운영 모니터링 포인트
- Consumer 통계의 PG/ES/HDFS 성공 건수
- ES 문서 수 증가 여부
- `mynews_daily_report_snapshot` 최신 날짜 upsert 여부
- `/api/v1/dashboard/admin/daily` 응답의 `exists`/`report`
- 키워드 품질(`top`/`trend` 분리, 조사 포함형 재발 여부)

## 11. 자주 나는 오류

### 11-1. `AUTH_REQUIRED`
- 원인: `ADMIN_TOKEN`이 placeholder이거나 만료됨
- 조치: 재로그인 후 새 token으로 재요청

### 11-2. 관리자 이메일인데 `role=user`
- 원인: `GOOGLE_ADMIN_EMAILS` 미주입 또는 backend 재생성 누락
- 조치:
```bash
$COMPOSE exec backend bash -lc "echo GOOGLE_ADMIN_EMAILS=\$GOOGLE_ADMIN_EMAILS"
$COMPOSE up -d --force-recreate backend
```

### 11-3. `trend_keywords`가 `top_keywords`와 동일
- 원인: baseline 데이터 부족 또는 조회 실패
- 조치: 기준일 이전 7일 데이터 적재 상태 확인 후 재실행

### 11-4. koNLPy 비활성
- 원인: Airflow 이미지 미재빌드 또는 기본 모드 사용
- 조치:
```bash
$COMPOSE build airflow-webserver airflow-scheduler airflow-worker
$COMPOSE up -d --force-recreate airflow-webserver airflow-scheduler airflow-worker
```

### 11-5. `AIRFLOW_TRIGGER_FAILED` 또는 `AIRFLOW_UNAVAILABLE`
- 원인: backend에 Airflow API 환경변수가 누락됐거나, Airflow 웹서버 인증/접속 실패
- 조치:
```bash
$COMPOSE exec backend bash -lc "echo AIRFLOW_API_URL=\$AIRFLOW_API_URL && \
 echo AIRFLOW_DAG_DAILY_REPORT_ID=\$AIRFLOW_DAG_DAILY_REPORT_ID && \
 echo AIRFLOW_API_USERNAME=\$AIRFLOW_API_USERNAME"
$COMPOSE logs --tail=150 backend
$COMPOSE logs --tail=150 airflow-webserver
```
