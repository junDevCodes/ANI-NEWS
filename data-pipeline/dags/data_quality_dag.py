"""데이터 품질 검증 DAG.

매일 새벽 2시(KST)에 전일 수집된 뉴스 데이터의 품질을 검증한다.
Bronze/Silver 레이어 데이터에 Expectation Suite를 적용하고 결과를 로깅한다.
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

PIPELINE_DIR = os.getenv("PIPELINE_DIR", "/opt/airflow/data-pipeline")
BACKEND_DIR = os.getenv("BACKEND_DIR", "/opt/airflow/backend")

DEFAULT_ARGS = {
    "owner": "data-team",
    "depends_on_past": False,
    "retries": 1,
    "retry_delay": timedelta(minutes=5),
    "email_on_failure": False,
    "email_on_retry": False,
}

REPORT_DATE_TEMPLATE = (
    '{{ (execution_date.in_timezone("Asia/Seoul") '
    '- macros.timedelta(days=1)).strftime("%Y-%m-%d") }}'
)


# ============================================================
# DAG 정의
# ============================================================

if HAS_AIRFLOW:
    with DAG(
        dag_id="data_quality_dag",
        default_args=DEFAULT_ARGS,
        description="매일 새벽 2시(KST) 데이터 품질 검증 (Bronze/Silver)",
        schedule_interval="0 2 * * *",
        start_date=datetime(2026, 2, 1, tzinfo=LOCAL_TZ),
        catchup=False,
        tags=["daily", "quality", "validation"],
        max_active_runs=1,
    ) as dag:

        validate_bronze = BashOperator(
            task_id="validate_bronze_layer",
            bash_command=(
                f"cd {PIPELINE_DIR} && "
                'echo "Bronze 레이어 품질 검증 시작" && '
                "python -c \""
                "from quality.validator import DataQualityValidator; "
                "v = DataQualityValidator(); "
                f"r = v.run('{REPORT_DATE_TEMPLATE}'); "
                "print(f'점수: {{r.score:.2%}}, 통과: {{r.passed}}/{{r.total_expectations}}')"
                "\" && "
                'echo "Bronze 검증 완료"'
            ),
            execution_timeout=timedelta(minutes=30),
        )

        notify_quality = BashOperator(
            task_id="notify_quality_result",
            bash_command=(
                'echo "=== 데이터 품질 검증 완료 ===" && '
                f'echo "대상 날짜: {REPORT_DATE_TEMPLATE}" && '
                'echo "실행 시각: $(date +%%Y-%%m-%%d\ %%H:%%M:%%S)"'
            ),
        )

        validate_bronze >> notify_quality


if __name__ == "__main__":
    if HAS_AIRFLOW:
        dag.test()
    else:
        print("Airflow가 설치되지 않아 DAG를 테스트할 수 없습니다.")
