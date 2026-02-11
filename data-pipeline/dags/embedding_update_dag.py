"""Embedding update DAG.

매일 임베딩이 비어 있는 기사에 대해 GMS(OpenAI-compatible) 임베딩을 생성한다.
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

EMBEDDING_BATCH_SIZE = int(os.getenv("EMBEDDING_BATCH_SIZE", "50"))
EMBEDDING_MAX_ROUNDS = int(os.getenv("EMBEDDING_MAX_ROUNDS", "0"))


if HAS_AIRFLOW:
    with DAG(
        dag_id="embedding_update_dag",
        default_args=DEFAULT_ARGS,
        description="매일 임베딩 미생성 기사 임베딩 배치 생성",
        schedule="0 3 * * *",
        start_date=datetime(2026, 2, 1, tzinfo=LOCAL_TZ),
        catchup=False,
        tags=["daily", "embedding", "gms", "pgvector"],
        max_active_runs=1,
    ) as dag:
        check_env = BashOperator(
            task_id="check_environment",
            bash_command=(
                'echo "=== 임베딩 환경 점검 ===" && '
                'if [ -z "$GMS_KEY" ]; then '
                '  echo "ERROR: GMS_KEY 미설정" && exit 1; '
                "fi && "
                'echo "GMS key 설정 완료" && '
                'echo "Python: $(which python3 || which python)" && '
                'echo "=== 환경 점검 완료 ==="'
            ),
        )

        check_pending = BashOperator(
            task_id="check_pending_articles",
            bash_command=(
                f"cd {BACKEND_DIR} && "
                "python manage.py generate_embeddings --dry-run "
                f"--batch-size {EMBEDDING_BATCH_SIZE} 2>&1 || "
                'echo "기사 확인 완료"'
            ),
        )

        generate_embeddings = BashOperator(
            task_id="generate_embeddings",
            bash_command=(
                f"cd {BACKEND_DIR} && "
                'echo "임베딩 생성 시작" && '
                "python manage.py generate_embeddings "
                f"--batch-size {EMBEDDING_BATCH_SIZE} "
                "--until-empty "
                f"--max-rounds {EMBEDDING_MAX_ROUNDS} && "
                'echo "임베딩 생성 완료"'
            ),
            retries=2,
            retry_delay=timedelta(minutes=5),
            execution_timeout=timedelta(hours=24),
        )

        notify = BashOperator(
            task_id="notify_embedding_done",
            bash_command=(
                'echo "=== 임베딩 배치 처리 완료 ===" && '
                'echo "배치 크기: {{ params.batch_size }}" && '
                'echo "최대 라운드: {{ params.max_rounds }}" && '
                'echo "실행 시각: $(date +%%Y-%%m-%%d\\ %%H:%%M:%%S)"'
            ),
            params={"batch_size": EMBEDDING_BATCH_SIZE, "max_rounds": EMBEDDING_MAX_ROUNDS},
        )

        check_env >> check_pending >> generate_embeddings >> notify


if __name__ == "__main__":
    if HAS_AIRFLOW:
        dag.test()
    else:
        print("Airflow가 설치되지 않아 DAG를 테스트할 수 없습니다.")
