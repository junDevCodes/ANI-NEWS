# 07. PIPELINE TEST100 로컬 실행 Runbook

## 0. 목적
- `dataset/test_100.csv`로 로컬 Docker 환경에서 파이프라인을 재현한다.
- PG/ES/HDFS 적재, Spark 일일 리포트(DB/JSON), 관리자 일일 리포트 API를 검증한다.
- 최신 변경사항(키워드 하이브리드 토크나이저, Google 관리자 자동 승격)을 확인한다.

## 1. 사전 조건
- OS: Windows + Git Bash
- 프로젝트 루트: `~/Desktop/S14P11M104`
- 테스트 날짜: `2025-10-10`

```bash
cd ~/Desktop/S14P11M104
COMPOSE="docker compose --profile core --profile pipeline"
```

## 2. 초기화 및 기동
```bash
$COMPOSE down -v --remove-orphans
$COMPOSE up -d
$COMPOSE run --rm airflow-init
$COMPOSE run --rm hdfs-init
$COMPOSE run --rm kafka-init
$COMPOSE run --rm es-init
$COMPOSE up -d airflow-webserver airflow-scheduler airflow-worker
$COMPOSE ps
```

```bash
$COMPOSE exec backend bash -lc "cd /app && python manage.py migrate"
```

## 3. Airflow 계정 확인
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

- 접속 URL: `http://localhost:8181`

## 4. 데이터셋 준비
```bash
mkdir -p data-pipeline/datasets
cp dataset/test_100.csv data-pipeline/datasets/test_100.csv
```

## 5. Kafka 적재
```bash
TOPIC="news_test100_$(date +%Y%m%d%H%M%S)"
GROUP_ID="test100-full-$(date +%Y%m%d%H%M%S)"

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

## 6. Consumer 실행 (PG/ES/HDFS 동시 저장)
```bash
$COMPOSE exec airflow-webserver bash -lc \
  "cd /opt/airflow/data-pipeline && \
   KAFKA_TOPIC_NEWS=$TOPIC python consumer/news_consumer.py --max-messages 100 --group-id $GROUP_ID"
```

성공 기준:
- 로그에 `PG 성공`, `ES 성공`, `HDFS 성공`이 모두 증가한다.

## 7. 저장 결과 확인

### 7-1. PostgreSQL
```bash
$COMPOSE exec -T postgres bash -lc \
  'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT COUNT(*) total, COUNT(DISTINCT url) uniq_url FROM mynews_article WHERE write_date::date = '\''2025-10-10'\'';"'
```

### 7-2. Elasticsearch
```bash
curl -s "http://localhost:9200/news/_count?pretty"
curl -s "http://localhost:9200/news/_search?size=5&sort=write_date:desc&pretty"
```

### 7-3. HDFS
```bash
MSYS_NO_PATHCONV=1 $COMPOSE exec -T hdfs-namenode hdfs dfs -count /user/news/realtime
MSYS_NO_PATHCONV=1 $COMPOSE exec -T hdfs-namenode hdfs dfs -ls /user/news/realtime | grep 20251010_ | wc -l
```

- 웹 확인: `http://localhost:9870/explorer.html#/user/news/realtime`

## 8. Spark 일일 리포트 생성 (DB upsert + 선택 JSON 저장)

### 8-1. 키워드 토크나이저 모드 확인
```bash
$COMPOSE exec airflow-webserver bash -lc \
  "echo REPORT_KEYWORD_TOKENIZER=\$REPORT_KEYWORD_TOKENIZER REPORT_KEYWORD_MIN_LEN=\$REPORT_KEYWORD_MIN_LEN"
```

### 8-2. dry-run
```bash
$COMPOSE exec airflow-webserver bash -lc \
  "cd /opt/airflow/data-pipeline && \
   python batch/spark_daily_report.py --date 2025-10-10 --use-spark --dry-run"
```

### 8-3. 실제 저장
```bash
$COMPOSE exec airflow-webserver bash -lc \
  "cd /opt/airflow/data-pipeline && \
   python batch/spark_daily_report.py --date 2025-10-10 --use-spark --output-dir /opt/airflow/data-pipeline/batch/daily_reports"
```

참고:
- 기본 저장소는 DB(`mynews_daily_report_snapshot`)
- `--output-dir` 지정 시 JSON 파일도 함께 저장

### 8-4. JSON 확인
```bash
$COMPOSE exec airflow-webserver bash -lc \
  "python -c 'import json; p=\"/opt/airflow/data-pipeline/batch/daily_reports/report_2025-10-10.json\"; d=json.load(open(p, encoding=\"utf-8\")); print(json.dumps(d, ensure_ascii=False, indent=2))'"
```

### 8-5. DB 리포트 확인
```bash
$COMPOSE exec -T postgres bash -lc \
  'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT report_date, analysis_engine, total_articles, updated_at FROM mynews_daily_report_snapshot ORDER BY report_date DESC LIMIT 5;"'
```

## 9. 키워드 품질 검증

### 9-1. `top_keywords` vs `trend_keywords` 분리 확인
```bash
$COMPOSE exec -T postgres bash -lc \
  'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT report_date, payload->'\''top_keywords'\'' AS top_keywords, payload->'\''trend_keywords'\'' AS trend_keywords FROM mynews_daily_report_snapshot WHERE report_date='\''2025-10-10'\'';"'
```

### 9-2. 조사 통합 확인 (`노벨평화상에` 제거)
```bash
$COMPOSE exec -T postgres bash -lc \
  "psql -U \"$POSTGRES_USER\" -d \"$POSTGRES_DB\" -c \"SELECT \
  EXISTS (SELECT 1 FROM mynews_daily_report_snapshot, jsonb_array_elements(payload->'top_keywords') elem WHERE report_date='2025-10-10' AND elem->>'keyword'='노벨평화상에') AS has_particle_top, \
  EXISTS (SELECT 1 FROM mynews_daily_report_snapshot, jsonb_array_elements(payload->'top_keywords') elem WHERE report_date='2025-10-10' AND elem->>'keyword'='노벨평화상') AS has_base_top;\""
```

성공 기준:
- `has_particle_top = f`
- `has_base_top = t`

## 10. Google 관리자 자동 승격 검증

### 10-1. 백엔드 런타임 환경변수 확인
```bash
$COMPOSE exec backend bash -lc "echo GOOGLE_ADMIN_EMAILS=\$GOOGLE_ADMIN_EMAILS"
```

### 10-2. 환경변수 반영을 위해 backend 재생성
```bash
$COMPOSE up -d --force-recreate backend
```

### 10-3. Google OAuth 재로그인 후 role 확인
```bash
$COMPOSE exec -T postgres bash -lc \
  "psql -U \"$POSTGRES_USER\" -d \"$POSTGRES_DB\" -c \"SELECT email, role FROM mynews_user WHERE email='ssafyaninews@gmail.com';\""
```

성공 기준:
- `ssafyaninews@gmail.com`의 `role = admin`

주의:
- 기존 access token 재사용 시 이전 role로 보일 수 있으므로 재로그인 후 새 token으로 확인한다.

## 11. 관리자 일일 리포트 API 확인

### 11-1. 단일 날짜 조회
```bash
ADMIN_TOKEN="<관리자_ACCESS_TOKEN>"
curl -s -H "Authorization: Bearer $ADMIN_TOKEN" \
  "http://localhost:8000/api/v1/dashboard/admin/daily?date=2025-10-10"
```

### 11-2. 미생성 날짜 비동기 생성 요청
```bash
curl -s -X POST -H "Authorization: Bearer $ADMIN_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"date":"2025-10-10","use_db":true}' \
  "http://localhost:8000/api/v1/dashboard/admin/daily/generate"
```

성공 기준:
- 최초 요청 시 `202 Accepted` + `data.status="queued"`
- 같은 날짜 중복 요청 시 `200 OK` + `data.status="already_queued"`

### 11-3. 프론트 병렬 요청 기준(date-1 / date / date+1)
```bash
curl -s -H "Authorization: Bearer $ADMIN_TOKEN" "http://localhost:8000/api/v1/dashboard/admin/daily?date=2025-10-09"
curl -s -H "Authorization: Bearer $ADMIN_TOKEN" "http://localhost:8000/api/v1/dashboard/admin/daily?date=2025-10-10"
curl -s -H "Authorization: Bearer $ADMIN_TOKEN" "http://localhost:8000/api/v1/dashboard/admin/daily?date=2025-10-11"
```

성공 기준:
- `success=true`
- `data.exists=true|false`
- 존재 날짜는 `data.report` JSON 반환, 미존재 날짜는 `report=null`

### 11-4. Airflow 트리거 환경변수 점검(backend)
```bash
$COMPOSE exec backend bash -lc \
  "echo AIRFLOW_API_URL=\$AIRFLOW_API_URL && \
   echo AIRFLOW_DAG_DAILY_REPORT_ID=\$AIRFLOW_DAG_DAILY_REPORT_ID && \
   echo AIRFLOW_API_USERNAME=\$AIRFLOW_API_USERNAME"
```

## 12. 자주 나는 오류

### 12-1. `AUTH_REQUIRED`
- 원인: `ADMIN_TOKEN`이 placeholder이거나 만료됨
- 조치: 재로그인 후 새 access token으로 재요청

### 12-2. `No FileSystem for scheme "C"`
- 원인: Git Bash 경로 변환
- 조치:
```bash
MSYS_NO_PATHCONV=1 $COMPOSE exec -T hdfs-namenode hdfs dfs -ls /user/news/realtime
```

### 12-3. 관리자 이메일인데 `role=user`
- 원인: `GOOGLE_ADMIN_EMAILS`가 backend 컨테이너에 주입되지 않았거나 컨테이너 재생성 누락
- 조치:
```bash
$COMPOSE exec backend bash -lc "echo GOOGLE_ADMIN_EMAILS=\$GOOGLE_ADMIN_EMAILS"
$COMPOSE up -d --force-recreate backend
```

### 12-4. koNLPy 미사용 상태로 동작
- 원인: Airflow 이미지 미재빌드 또는 `REPORT_KEYWORD_TOKENIZER` 기본값 사용
- 조치:
```bash
$COMPOSE build airflow-webserver airflow-scheduler airflow-worker
$COMPOSE up -d --force-recreate airflow-webserver airflow-scheduler airflow-worker
```

### 12-5. `AIRFLOW_TRIGGER_FAILED` 또는 `AIRFLOW_UNAVAILABLE`
- 원인: backend에 Airflow API 환경변수가 누락되었거나 Airflow 인증 정보가 불일치
- 조치:
```bash
$COMPOSE exec backend bash -lc \
  "echo AIRFLOW_API_URL=\$AIRFLOW_API_URL && \
   echo AIRFLOW_DAG_DAILY_REPORT_ID=\$AIRFLOW_DAG_DAILY_REPORT_ID && \
   echo AIRFLOW_API_USERNAME=\$AIRFLOW_API_USERNAME"
```
