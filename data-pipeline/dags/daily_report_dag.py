"""일간 뉴스 리포트 DAG.

매일 새벽 1시(KST)에 다음 작업을 순차 실행한다.
1. 환경 점검
2. 플랫폼 통계 사전집계
3. Spark 일간 리포트 생성
4. 리포트 생성 알림
5. PostgreSQL -> Elasticsearch 동기화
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

BATCH_DIR = os.getenv("BATCH_DIR", "/opt/airflow/data-pipeline/batch")
BACKEND_DIR = os.getenv("BACKEND_DIR", "/opt/airflow/backend")
REPORT_OUTPUT_DIR = os.path.join(BATCH_DIR, "daily_reports")

DEFAULT_ARGS = {
    "owner": "data-team",
    "depends_on_past": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
    "execution_timeout": timedelta(hours=1),
    "sla": timedelta(hours=2),
    "email_on_failure": False,
    "email_on_retry": False,
}

REPORT_DATE_TEMPLATE = (
    '{{ dag_run.conf.get("report_date") if dag_run and dag_run.conf and dag_run.conf.get("report_date") '
    'else (execution_date.in_timezone("Asia/Seoul") - macros.timedelta(days=1)).strftime("%Y-%m-%d") }}'
)
USE_DB_OPTION_TEMPLATE = (
    '{{ "--use-db" if (not dag_run) or (not dag_run.conf) or dag_run.conf.get("use_db", true) else "" }}'
)


# ============================================================
# DAG 정의
# ============================================================

if HAS_AIRFLOW:
    with DAG(
        dag_id="daily_report_dag",
        default_args=DEFAULT_ARGS,
        description="매일 새벽 1시(KST) Spark 일간 뉴스 리포트 생성 및 ES 동기화",
        schedule="0 1 * * *",
        start_date=datetime(2026, 2, 1, tzinfo=LOCAL_TZ),
        catchup=False,
        tags=["daily", "report", "spark", "elasticsearch"],
        max_active_runs=1,
    ) as dag:
        check_env = BashOperator(
            task_id="check_environment",
            bash_command=(
                'echo "=== 환경 점검 시작 ===" && '
                'echo "현재 디렉토리: $(pwd)" && '
                'echo "Python 경로: $(which python3 || which python)" && '
                'echo "Spark 경로: $(which spark-submit 2>/dev/null || echo \'Spark 미설치\')" && '
                'echo "HDFS 상태:" && '
                "hdfs dfsadmin -report 2>/dev/null | head -5 || "
                'echo "HDFS 미사용 환경" && '
                f'echo "배치 디렉토리:" && ls -la {BATCH_DIR}/ 2>/dev/null || '
                'echo "배치 디렉토리 확인 불가" && '
                'echo "=== 환경 점검 완료 ==="'
            ),
        )

        aggregate_stats = BashOperator(
            task_id="aggregate_platform_stats",
            bash_command=(
                f"cd {BACKEND_DIR} && "
                'echo "플랫폼 통계 사전집계 시작" && '
                "python manage.py aggregate_stats "
                f"--date {REPORT_DATE_TEMPLATE} && "
                'echo "플랫폼 통계 집계 완료"'
            ),
            retries=3,
            retry_delay=timedelta(minutes=2),
        )

        generate_report = BashOperator(
            task_id="generate_daily_report",
            bash_command=(
                f"cd {BATCH_DIR} && "
                'echo "일간 리포트 생성 시작" && '
                f"python {BATCH_DIR}/spark_daily_report.py "
                f"--date {REPORT_DATE_TEMPLATE} "
                f"{USE_DB_OPTION_TEMPLATE} "
                f"--output-dir {REPORT_OUTPUT_DIR} "
                "--use-spark && "
                'echo "일간 리포트 생성 완료"'
            ),
            retries=2,
            retry_delay=timedelta(minutes=2),
        )

        notify = BashOperator(
            task_id="notify_report_generated",
            bash_command=(
                f'echo "리포트 생성 완료: {REPORT_OUTPUT_DIR}/'
                f'report_{REPORT_DATE_TEMPLATE}.json" && '
                f"ls -la {REPORT_OUTPUT_DIR}/ 2>/dev/null || "
                'echo "daily_reports 디렉토리 미존재"'
            ),
        )

        sync_es = BashOperator(
            task_id="sync_elasticsearch",
            bash_command=(
                f"cd {BACKEND_DIR} && "
                'echo "PostgreSQL -> Elasticsearch 동기화 시작" && '
                "python manage.py sync_elasticsearch "
                f"--since {REPORT_DATE_TEMPLATE} && "
                'echo "ES 동기화 완료"'
            ),
            retries=2,
            retry_delay=timedelta(minutes=1),
        )

        check_env >> aggregate_stats >> generate_report >> notify >> sync_es


if __name__ == "__main__":
    if HAS_AIRFLOW:
        dag.test()
    else:
        print("Airflow가 설치되지 않아 DAG를 테스트할 수 없습니다.")
