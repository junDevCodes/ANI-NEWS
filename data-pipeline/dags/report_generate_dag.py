"""리포트 비동기 생성 DAG.

수동 API 요청이나 누락 스캔 DAG에서 트리거된 기간/날짜 리포트를 생성한다.
period가 week/month/year인 경우 해당 구간의 누락 daily 스냅샷을 먼저 보정한 뒤
최종 기간 리포트를 생성한다.
"""

import os
import subprocess
from datetime import date, datetime, timedelta

try:
    import pendulum
    import psycopg2
    from airflow import DAG
    from airflow.operators.bash import BashOperator
    from airflow.operators.python import PythonOperator

    HAS_AIRFLOW = True
except ImportError:
    HAS_AIRFLOW = False


LOCAL_TZ = pendulum.timezone("Asia/Seoul") if HAS_AIRFLOW else None
BATCH_DIR = os.getenv("BATCH_DIR", "/opt/airflow/data-pipeline/batch")
DEFAULT_ARGS = {
    "owner": "data-team",
    "depends_on_past": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=3),
    "execution_timeout": timedelta(hours=2),
    "email_on_failure": False,
    "email_on_retry": False,
}

PERIOD_DAILY = "daily"
PERIOD_WEEK = "week"
PERIOD_MONTH = "month"
PERIOD_YEAR = "year"
PERIOD_CHOICES = {PERIOD_DAILY, PERIOD_WEEK, PERIOD_MONTH, PERIOD_YEAR}


def _coerce_bool(value, default=True):
    """문자열/숫자 입력을 bool 값으로 변환한다."""
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"1", "true", "y", "yes", "on"}:
            return True
        if lowered in {"0", "false", "n", "no", "off"}:
            return False
    if isinstance(value, (int, float)):
        return bool(value)
    return default


def _resolve_request(context):
    """dag_run.conf를 읽어 리포트 생성 요청을 정규화한다."""
    dag_run = context.get("dag_run")
    conf = dag_run.conf if dag_run and dag_run.conf else {}

    default_date = pendulum.now("Asia/Seoul").subtract(days=1).strftime("%Y-%m-%d")
    report_date = str(conf.get("report_date") or default_date).strip()
    period = str(conf.get("period") or PERIOD_DAILY).strip().lower()
    if period not in PERIOD_CHOICES:
        period = PERIOD_DAILY

    return {
        "period": period,
        "report_date": report_date,
        "use_db": _coerce_bool(conf.get("use_db", True), True),
        "use_spark": _coerce_bool(conf.get("use_spark", True), True),
    }


def _resolve_period_range(report_date, period):
    """기간 타입과 기준일로 캘린더 구간을 계산한다."""
    base_date = datetime.strptime(report_date, "%Y-%m-%d").date()
    if period == PERIOD_WEEK:
        start = base_date - timedelta(days=base_date.weekday())
        return start, start + timedelta(days=6)
    if period == PERIOD_MONTH:
        start = base_date.replace(day=1)
        if start.month == 12:
            next_month = start.replace(year=start.year + 1, month=1, day=1)
        else:
            next_month = start.replace(month=start.month + 1, day=1)
        return start, next_month - timedelta(days=1)
    if period == PERIOD_YEAR:
        return base_date.replace(month=1, day=1), base_date.replace(month=12, day=31)
    return base_date, base_date


def _db_connection():
    """daily snapshot 조회용 PostgreSQL 연결을 생성한다."""
    return psycopg2.connect(
        host=os.getenv("DB_HOST", "postgres"),
        port=os.getenv("DB_PORT", "5432"),
        database=os.getenv("DB_NAME", "custom_news"),
        user=os.getenv("DB_USERNAME", "ssafy"),
        password=os.getenv("DB_PASSWORD", "ssafy"),
    )


def _run_report_command(period, report_date, use_db=True, use_spark=True):
    """spark_daily_report.py를 period/date 기준으로 실행한다."""
    command = [
        "python",
        f"{BATCH_DIR}/spark_daily_report.py",
        "--period",
        period,
        "--date",
        report_date,
    ]
    if use_db:
        command.append("--use-db")
    if use_spark:
        command.append("--use-spark")

    print(f"[report_generate_dag] 실행 명령: {' '.join(command)}")
    subprocess.run(command, cwd=BATCH_DIR, check=True)


def detect_missing_daily(**context):
    """period 리포트 생성 전 필요한 daily 누락 날짜를 계산한다."""
    request = _resolve_request(context)
    period = request["period"]
    report_date = request["report_date"]

    if period == PERIOD_DAILY:
        print("[report_generate_dag] period=daily 이므로 daily 보정이 필요하지 않습니다.")
        return []

    period_start, period_end = _resolve_period_range(report_date, period)
    target_dates = [
        period_start + timedelta(days=offset)
        for offset in range((period_end - period_start).days + 1)
    ]

    conn = _db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT report_date
                FROM mynews_daily_report_snapshot
                WHERE report_date BETWEEN %s AND %s
                """,
                (period_start.strftime("%Y-%m-%d"), period_end.strftime("%Y-%m-%d")),
            )
            existing = {row[0] for row in cursor.fetchall()}
    finally:
        conn.close()

    missing_dates = [
        target_date.strftime("%Y-%m-%d")
        for target_date in target_dates
        if target_date not in existing
    ]
    print(
        f"[report_generate_dag] daily 누락 탐지 완료: period={period}, "
        f"range={period_start}~{period_end}, missing={len(missing_dates)}"
    )
    return missing_dates


def generate_missing_daily(**context):
    """누락된 daily snapshot을 선행 생성한다."""
    request = _resolve_request(context)
    missing_dates = context["ti"].xcom_pull(task_ids="detect_missing_daily") or []

    if not missing_dates:
        print("[report_generate_dag] 누락된 daily 리포트가 없습니다.")
        return

    for missing_date in missing_dates:
        _run_report_command(
            period=PERIOD_DAILY,
            report_date=missing_date,
            use_db=request["use_db"],
            use_spark=request["use_spark"],
        )


def generate_requested_report(**context):
    """요청된 기간/날짜 리포트를 최종 생성한다."""
    request = _resolve_request(context)
    _run_report_command(
        period=request["period"],
        report_date=request["report_date"],
        use_db=request["use_db"],
        use_spark=request["use_spark"],
    )


if HAS_AIRFLOW:
    with DAG(
        dag_id="report_generate_dag",
        default_args=DEFAULT_ARGS,
        description="누락/수동 리포트 비동기 생성 DAG",
        schedule=None,
        start_date=datetime(2026, 2, 1, tzinfo=LOCAL_TZ),
        catchup=False,
        tags=["report", "generate", "daily", "periodic"],
        max_active_runs=1,
    ) as dag:
        check_env = BashOperator(
            task_id="check_environment",
            bash_command=(
                'echo "=== report_generate_dag 환경 점검 ===" && '
                f'echo "BATCH_DIR={BATCH_DIR}" && '
                'echo "Python: $(which python)" && '
                'echo "=== 환경 점검 완료 ==="'
            ),
        )

        detect_missing = PythonOperator(
            task_id="detect_missing_daily",
            python_callable=detect_missing_daily,
        )

        generate_missing = PythonOperator(
            task_id="generate_missing_daily",
            python_callable=generate_missing_daily,
        )

        generate_report = PythonOperator(
            task_id="generate_requested_report",
            python_callable=generate_requested_report,
        )

        notify = BashOperator(
            task_id="notify_completed",
            bash_command='echo "report_generate_dag 실행 완료"',
        )

        check_env >> detect_missing >> generate_missing >> generate_report >> notify


if __name__ == "__main__":
    if HAS_AIRFLOW:
        dag.test()
    else:
        print("Airflow가 설치되지 않아 DAG 테스트를 실행할 수 없습니다.")
