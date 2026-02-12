"""누락 리포트 탐지/큐잉 DAG.

매일 1회 야간 스캔으로 daily/week/month/year 스냅샷 누락을 탐지하고
report_generate_dag를 비동기로 트리거한다.
"""

import os
from datetime import datetime, timedelta

try:
    import pendulum
    import psycopg2
    import requests
    from airflow import DAG
    from airflow.operators.bash import BashOperator
    from airflow.operators.python import PythonOperator

    HAS_AIRFLOW = True
except ImportError:
    HAS_AIRFLOW = False


LOCAL_TZ = pendulum.timezone("Asia/Seoul") if HAS_AIRFLOW else None
DEFAULT_ARGS = {
    "owner": "data-team",
    "depends_on_past": False,
    "retries": 1,
    "retry_delay": timedelta(minutes=5),
    "execution_timeout": timedelta(hours=1),
    "email_on_failure": False,
    "email_on_retry": False,
}

PERIOD_WEEK = "week"
PERIOD_MONTH = "month"
PERIOD_YEAR = "year"


def _db_connection():
    """누락 스냅샷 조회용 PostgreSQL 연결을 생성한다."""
    return psycopg2.connect(
        host=os.getenv("DB_HOST", "postgres"),
        port=os.getenv("DB_PORT", "5432"),
        database=os.getenv("DB_NAME", "custom_news"),
        user=os.getenv("DB_USERNAME", "ssafy"),
        password=os.getenv("DB_PASSWORD", "ssafy"),
    )


def _resolve_scan_range():
    """스캔 기간 시작/종료일을 계산한다."""
    scan_days = int(os.getenv("REPORT_MISSING_SCAN_DAYS", "30"))
    end_date = pendulum.now("Asia/Seoul").subtract(days=1).date()
    start_date = end_date - timedelta(days=max(scan_days - 1, 0))
    return start_date, end_date


def _resolve_period_range(period, base_date):
    """period와 기준일로 캘린더 구간을 계산한다."""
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


def _trigger_report_generate(period, report_date):
    """report_generate_dag를 REST API로 비동기 트리거한다."""
    airflow_api_url = os.getenv("AIRFLOW_API_URL", "http://airflow-webserver:8080").rstrip("/")
    airflow_username = os.getenv("AIRFLOW_API_USERNAME", "admin")
    airflow_password = os.getenv("AIRFLOW_API_PASSWORD", "admin")
    report_generate_dag_id = os.getenv("AIRFLOW_DAG_REPORT_GENERATE_ID", "report_generate_dag")
    dag_run_id = f"report-{period}-{report_date.strftime('%Y%m%d')}"

    endpoint = f"{airflow_api_url}/api/v1/dags/{report_generate_dag_id}/dagRuns"
    payload = {
        "dag_run_id": dag_run_id,
        "conf": {
            "period": period,
            "report_date": report_date.strftime("%Y-%m-%d"),
            "use_db": True,
            "use_spark": True,
        },
    }
    auth = (airflow_username, airflow_password) if airflow_username and airflow_password else None

    response = requests.post(endpoint, json=payload, auth=auth, timeout=10)
    if response.status_code in (200, 201):
        return "queued", dag_run_id
    if response.status_code == 409:
        return "already_queued", dag_run_id
    raise RuntimeError(f"trigger_failed(status={response.status_code})")


def scan_and_trigger_missing_reports(**_context):
    """누락 daily/periodic 스냅샷을 탐지해 생성 DAG를 큐잉한다."""
    start_date, end_date = _resolve_scan_range()
    target_daily_dates = [
        start_date + timedelta(days=offset)
        for offset in range((end_date - start_date).days + 1)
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
                (start_date.strftime("%Y-%m-%d"), end_date.strftime("%Y-%m-%d")),
            )
            existing_daily = {row[0] for row in cursor.fetchall()}

            cursor.execute(
                """
                SELECT period_type, period_start, period_end
                FROM mynews_period_report_snapshot
                WHERE period_end >= %s
                  AND period_start <= %s
                """,
                (start_date.strftime("%Y-%m-%d"), end_date.strftime("%Y-%m-%d")),
            )
            existing_periodic = {(row[0], row[1], row[2]) for row in cursor.fetchall()}
    finally:
        conn.close()

    missing_items = []
    for target_date in target_daily_dates:
        if target_date not in existing_daily:
            missing_items.append(("daily", target_date))

    required_periods = set()
    for target_date in target_daily_dates:
        for period in (PERIOD_WEEK, PERIOD_MONTH, PERIOD_YEAR):
            period_start, period_end = _resolve_period_range(period, target_date)
            required_periods.add((period, period_start, period_end))

    for period, period_start, period_end in sorted(required_periods):
        if (period, period_start, period_end) not in existing_periodic:
            missing_items.append((period, period_end))

    queued = 0
    already_queued = 0
    failed = 0
    for period, report_date in missing_items:
        try:
            trigger_status, dag_run_id = _trigger_report_generate(period, report_date)
            print(
                f"[report_missing_scan_dag] trigger={trigger_status} "
                f"period={period} date={report_date} dag_run_id={dag_run_id}"
            )
            if trigger_status == "queued":
                queued += 1
            else:
                already_queued += 1
        except Exception as exc:
            failed += 1
            print(
                f"[report_missing_scan_dag] trigger_failed period={period} date={report_date} "
                f"reason={exc}"
            )

    summary = {
        "start_date": start_date.strftime("%Y-%m-%d"),
        "end_date": end_date.strftime("%Y-%m-%d"),
        "missing_total": len(missing_items),
        "queued": queued,
        "already_queued": already_queued,
        "failed": failed,
    }
    print(f"[report_missing_scan_dag] summary={summary}")
    return summary


if HAS_AIRFLOW:
    with DAG(
        dag_id="report_missing_scan_dag",
        default_args=DEFAULT_ARGS,
        description="누락 리포트 탐지 후 report_generate_dag 큐잉",
        schedule="30 2 * * *",
        start_date=datetime(2026, 2, 1, tzinfo=LOCAL_TZ),
        catchup=False,
        tags=["report", "scan", "missing"],
        max_active_runs=1,
    ) as dag:
        check_env = BashOperator(
            task_id="check_environment",
            bash_command=(
                'echo "=== report_missing_scan_dag 환경 점검 ===" && '
                'echo "SCAN_DAYS=${REPORT_MISSING_SCAN_DAYS:-30}" && '
                'echo "TARGET_DAG=${AIRFLOW_DAG_REPORT_GENERATE_ID:-report_generate_dag}" && '
                'echo "=== 환경 점검 완료 ==="'
            ),
        )

        scan_and_trigger = PythonOperator(
            task_id="scan_and_trigger_missing_reports",
            python_callable=scan_and_trigger_missing_reports,
        )

        check_env >> scan_and_trigger


if __name__ == "__main__":
    if HAS_AIRFLOW:
        dag.test()
    else:
        print("Airflow가 설치되지 않아 DAG 테스트를 실행할 수 없습니다.")
