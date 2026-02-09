"""뉴스 수집 DAG

1시간마다 실행되어 RSS 피드에서 뉴스를 수집하고 Kafka로 전송한다.

태스크 흐름:
1. RSS 피드 수집 → Kafka 전송
2. Kafka 메시지 소비 → PG/ES/HDFS 저장
3. 결과 알림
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

DEFAULT_ARGS = {
    "owner": "data-team",
    "depends_on_past": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=3),
    "email_on_failure": False,
    "email_on_retry": False,
}

# 컨슈머 최대 메시지 수 (무한 루프 방지)
MAX_CONSUMER_MESSAGES = int(os.getenv("MAX_CONSUMER_MESSAGES", "500"))


# ============================================================
# DAG 정의
# ============================================================

if HAS_AIRFLOW:
    with DAG(
        dag_id="news_collection_dag",
        default_args=DEFAULT_ARGS,
        description="1시간마다 RSS 뉴스 수집 및 3개 저장소 분산 저장",
        schedule="0 * * * *",
        start_date=datetime(2026, 2, 1, tzinfo=LOCAL_TZ),
        catchup=False,
        tags=["hourly", "news", "rss", "kafka"],
        max_active_runs=1,
    ) as dag:

        # --------------------------------------------------
        # 1. RSS 피드 수집 → Kafka 전송
        # --------------------------------------------------
        collect_news = BashOperator(
            task_id="collect_rss_news",
            bash_command=(
                f"cd {PIPELINE_DIR} && "
                'echo "RSS 뉴스 수집 시작" && '
                "python -m producer.rss_producer --once && "
                'echo "RSS 뉴스 수집 완료"'
            ),
            retries=2,
            retry_delay=timedelta(minutes=2),
            execution_timeout=timedelta(minutes=30),
        )

        # --------------------------------------------------
        # 2. Kafka 메시지 소비 → PG/ES/HDFS 저장
        # --------------------------------------------------
        consume_news = BashOperator(
            task_id="consume_kafka_messages",
            bash_command=(
                f"cd {PIPELINE_DIR} && "
                'echo "Kafka 메시지 소비 시작" && '
                "python -m consumer.news_consumer "
                f"--max-messages {MAX_CONSUMER_MESSAGES} && "
                'echo "Kafka 메시지 소비 완료"'
            ),
            retries=1,
            retry_delay=timedelta(minutes=2),
            execution_timeout=timedelta(minutes=30),
        )

        # --------------------------------------------------
        # 3. 결과 알림
        # --------------------------------------------------
        notify = BashOperator(
            task_id="notify_collection_done",
            bash_command=(
                'echo "=== 뉴스 수집 파이프라인 완료 ===" && '
                'echo "실행 시각: $(date +%%Y-%%m-%%d\\ %%H:%%M:%%S)"'
            ),
        )

        # 태스크 의존성
        collect_news >> consume_news >> notify


# ============================================================
# 직접 실행용 (로컬 테스트)
# ============================================================

if __name__ == "__main__":
    if HAS_AIRFLOW:
        dag.test()
    else:
        print("Airflow가 설치되지 않아 DAG를 테스트할 수 없습니다.")
