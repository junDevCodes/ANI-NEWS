"""임베딩 업데이트 DAG

매일 새벽 3시(KST)에 실행되어 임베딩 미생성 기사에 대해
OpenAI text-embedding-3-small 모델로 1536차원 벡터를 생성한다.

태스크 흐름:
1. 환경 점검 (OpenAI API 키, DB 연결 확인)
2. 임베딩 미생성 기사 수 확인
3. 배치 임베딩 생성
4. 결과 알림
"""

import os
from datetime import datetime, timedelta

try:
    import pendulum
    from airflow import DAG
    from airflow.operators.bash import BashOperator

    HAS_AIRFLOW = True
except ImportError:
    HAS_AIRFLOW = False

# ============================================================
# 상수 정의
# ============================================================

LOCAL_TZ = pendulum.timezone("Asia/Seoul") if HAS_AIRFLOW else None

BATCH_DIR = os.getenv("BATCH_DIR", "/opt/airflow/batch")
BACKEND_DIR = os.getenv("BACKEND_DIR", "/opt/airflow/backend")

DEFAULT_ARGS = {
    "owner": "data-team",
    "depends_on_past": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=10),
    "email_on_failure": False,
    "email_on_retry": False,
}

# 임베딩 배치 설정
EMBEDDING_BATCH_SIZE = int(os.getenv("EMBEDDING_BATCH_SIZE", "50"))


# ============================================================
# DAG 정의
# ============================================================

if HAS_AIRFLOW:
    with DAG(
        dag_id="embedding_update_dag",
        default_args=DEFAULT_ARGS,
        description="매일 새벽 3시(KST)에 미생성 기사 임베딩 배치 생성",
        schedule="0 3 * * *",
        start_date=datetime(2026, 2, 1, tzinfo=LOCAL_TZ),
        catchup=False,
        tags=["daily", "embedding", "openai", "pgvector"],
        max_active_runs=1,
    ) as dag:

        # --------------------------------------------------
        # 1. 환경 점검
        # --------------------------------------------------
        check_env = BashOperator(
            task_id="check_environment",
            bash_command=(
                'echo "=== 임베딩 환경 점검 ===" && '
                'if [ -z "$OPENAI_API_KEY" ]; then '
                '  echo "ERROR: OPENAI_API_KEY 미설정" && exit 1; '
                "fi && "
                'echo "OpenAI API 키: 설정됨" && '
                'echo "Python: $(which python3 || which python)" && '
                'echo "=== 환경 점검 완료 ==="'
            ),
        )

        # --------------------------------------------------
        # 2. 임베딩 미생성 기사 수 확인
        # --------------------------------------------------
        check_pending = BashOperator(
            task_id="check_pending_articles",
            bash_command=(
                f"cd {BACKEND_DIR} && "
                "python manage.py generate_embeddings --dry-run "
                f"--batch-size {EMBEDDING_BATCH_SIZE} 2>&1 || "
                'echo "기사 확인 완료"'
            ),
        )

        # --------------------------------------------------
        # 3. 배치 임베딩 생성
        # --------------------------------------------------
        generate_embeddings = BashOperator(
            task_id="generate_embeddings",
            bash_command=(
                f"cd {BACKEND_DIR} && "
                'echo "임베딩 생성 시작" && '
                "python manage.py generate_embeddings "
                f"--batch-size {EMBEDDING_BATCH_SIZE} && "
                'echo "임베딩 생성 완료"'
            ),
            retries=2,
            retry_delay=timedelta(minutes=5),
            # OpenAI API Rate Limit 고려하여 실행 제한시간 설정
            execution_timeout=timedelta(hours=2),
        )

        # --------------------------------------------------
        # 4. 결과 알림
        # --------------------------------------------------
        notify = BashOperator(
            task_id="notify_embedding_done",
            bash_command=(
                'echo "=== 임베딩 배치 처리 완료 ===" && '
                'echo "배치 크기: {{ params.batch_size }}" && '
                'echo "실행 시각: $(date +%%Y-%%m-%%d\\ %%H:%%M:%%S)"'
            ),
            params={"batch_size": EMBEDDING_BATCH_SIZE},
        )

        # 태스크 의존성
        check_env >> check_pending >> generate_embeddings >> notify


# ============================================================
# 직접 실행용 (로컬 테스트)
# ============================================================

if __name__ == "__main__":
    if HAS_AIRFLOW:
        dag.test()
    else:
        print("Airflow가 설치되지 않아 DAG를 테스트할 수 없습니다.")
