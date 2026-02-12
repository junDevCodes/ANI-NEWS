# 08. GMS/Gemini 마이그레이션 계획

## 1. 목적/배경
- 임베딩 호출을 OpenAI 직통에서 GMS OpenAI-compatible 경로로 전환한다.
- 챗봇/요약 LLM 경로를 Gemini 단일 경로로 고정한다.
- `.env`/Compose/코드/문서에서 `OPENAI_*`, `LLM_PROVIDER` 의존을 제거한다.

## 2. 변경 파일 목록

### 코드
- `backend/config/settings/base.py`
- `backend/config/settings/testing.py`
- `backend/chat/services/openai_service.py`
- `backend/common/management/commands/generate_embeddings.py`
- `backend/common/tests/test_generate_embeddings.py`
- `data-pipeline/config.py`
- `data-pipeline/batch/embedding_service.py`
- `data-pipeline/batch/tests/test_embedding_service.py`
- `data-pipeline/dags/embedding_update_dag.py`
- `data-pipeline/dags/tests/test_dag_definitions.py`
- `docker-compose.yml`
- `.env`

### 문서
- `docs/07_PIPELINE_TEST100_RUNBOOK.md`
- `docs/SETUP_GUIDE.md`
- `docs/08_GMS_GEMINI_MIGRATION_PLAN.md` (본 문서)

## 3. 환경변수 마이그레이션 표 (`OLD -> NEW`)

| 기존 키 | 신규 키 | 비고 |
|---|---|---|
| `LLM_PROVIDER` | 제거 | 챗봇은 Gemini 고정 |
| `OPENAI_API_KEY` | `GMS_KEY` | 임베딩 인증 키 |
| `OPENAI_BASE_URL` | `GMS_OPENAI_BASE_URL` | 기본 `https://gms.ssafy.io/gmsapi/api.openai.com/v1` |
| `OPENAI_MODEL` | 제거 | 챗봇은 `GEMINI_MODEL` 사용 |
| `OPENAI_EMBEDDING_MODEL` | `GMS_EMBEDDING_MODEL` | 기본 `text-embedding-3-small` |
| `OPENAI_EMBEDDING_DIMENSIONS` | `GMS_EMBEDDING_DIMENSIONS` | 기본 `1536` |
| `GEMINI_API_KEY` | 유지 | 챗봇 API 키 |
| `GEMINI_MODEL` | 유지 | 기본 `gemini-2.5-flash` |
| `LLM_TIMEOUT_SECONDS` | 유지 | 챗봇 타임아웃 |

## 4. 롤아웃 절차
1. 코드 반영 및 테스트 수정 반영
2. `.env` 정리 (`OPENAI_*`, `LLM_PROVIDER` 제거)
3. 이미지 재빌드
4. 컨테이너 재생성
5. 통합 검증 실행

권장 명령:
```bash
docker compose --profile core --profile pipeline build backend airflow-webserver airflow-scheduler airflow-worker
docker compose --profile core --profile pipeline up -d --force-recreate backend airflow-webserver airflow-scheduler airflow-worker
```

## 5. 검증 절차

### 임베딩
1. `python manage.py generate_embeddings --dry-run --batch-size 50`
2. `python manage.py generate_embeddings --batch-size 50`
3. `SELECT COUNT(embedding) ...` 확인 (`> 0`)

### 챗봇
1. 채팅 API 호출
2. Gemini 응답 스트림 확인
3. OpenAI 분기 코드 미사용 확인

### DAG
1. `embedding_update_dag.py` 환경 체크가 `GMS_KEY`를 검사하는지 확인
2. `data-pipeline/dags/tests/test_dag_definitions.py` 통과 확인

## 6. 롤백 절차
1. 직전 안정 커밋으로 되돌림
2. `.env`를 이전 OpenAI 체계로 복원
3. 이미지 재빌드/재기동

## 7. 완료 기준
- 런타임에서 `OPENAI_API_KEY`, `LLM_PROVIDER`를 요구하지 않는다.
- 챗봇이 Gemini 단일 경로로 동작한다.
- 임베딩이 `GMS_KEY + GMS_OPENAI_BASE_URL` 경로로 생성된다.
- `COUNT(embedding)` 값이 증가한다.
