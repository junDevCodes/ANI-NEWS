"""파이프라인 커스텀 Prometheus 메트릭.

각 컴포넌트(Producer, Consumer, Batch)에서 사용하는 메트릭을 정의한다.
metrics_enabled=False 환경에서는 NoOp 객체를 반환하여 메트릭 코드가 안전하게 무시된다.
"""

try:
    from prometheus_client import Counter, Gauge, Histogram, start_http_server

    _HAS_PROMETHEUS = True
except ImportError:
    _HAS_PROMETHEUS = False


class _NoOpMetric:
    """메트릭 미사용 시 안전한 NoOp 객체."""

    def labels(self, *args, **kwargs):
        return self

    def inc(self, *args, **kwargs):
        pass

    def dec(self, *args, **kwargs):
        pass

    def set(self, *args, **kwargs):
        pass

    def observe(self, *args, **kwargs):
        pass


# ============================================================
# Producer 메트릭
# ============================================================

if _HAS_PROMETHEUS:
    ARTICLES_PARSED = Counter(
        "pipeline_articles_parsed_total",
        "RSS에서 파싱된 기사 수",
        ["category"],
    )
    ARTICLES_PRODUCED = Counter(
        "pipeline_articles_produced_total",
        "Kafka로 전송된 기사 수",
        ["category", "status"],
    )
    PRODUCER_LATENCY = Histogram(
        "pipeline_producer_latency_seconds",
        "RSS 수집→Kafka 전송 지연시간",
        buckets=[0.1, 0.5, 1.0, 2.0, 5.0, 10.0],
    )

    # ============================================================
    # Consumer 메트릭
    # ============================================================

    MESSAGES_CONSUMED = Counter(
        "pipeline_messages_consumed_total",
        "소비된 Kafka 메시지 수",
        ["status"],
    )
    STORAGE_WRITE_LATENCY = Histogram(
        "pipeline_storage_write_seconds",
        "저장소별 쓰기 지연시간",
        ["storage"],
        buckets=[0.01, 0.05, 0.1, 0.5, 1.0, 5.0],
    )
    CONSUMER_LAG = Gauge(
        "pipeline_consumer_lag",
        "Kafka Consumer lag (미처리 메시지 수)",
        ["topic", "partition"],
    )
    DLQ_MESSAGES = Counter(
        "pipeline_dlq_messages_total",
        "DLQ로 전송된 메시지 수",
        ["error_type"],
    )

    # ============================================================
    # Batch 메트릭
    # ============================================================

    EMBEDDINGS_GENERATED = Counter(
        "pipeline_embeddings_generated_total",
        "생성된 임베딩 수",
        ["status"],
    )
    EMBEDDING_LATENCY = Histogram(
        "pipeline_embedding_api_seconds",
        "OpenAI 임베딩 API 호출 지연시간",
        buckets=[0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0],
    )
    SPARK_JOB_DURATION = Histogram(
        "pipeline_spark_job_seconds",
        "Spark 잡 실행 시간",
        ["job_name"],
        buckets=[10, 30, 60, 120, 300, 600],
    )

    # ============================================================
    # 데이터 품질 메트릭
    # ============================================================

    DATA_QUALITY_SCORE = Gauge(
        "pipeline_data_quality_score",
        "데이터 품질 점수 (0~1)",
        ["layer", "suite"],
    )
    QUALITY_VIOLATIONS = Counter(
        "pipeline_quality_violations_total",
        "데이터 품질 위반 수",
        ["expectation", "severity"],
    )
else:
    # prometheus_client 미설치 시 NoOp 대체
    ARTICLES_PARSED = _NoOpMetric()
    ARTICLES_PRODUCED = _NoOpMetric()
    PRODUCER_LATENCY = _NoOpMetric()
    MESSAGES_CONSUMED = _NoOpMetric()
    STORAGE_WRITE_LATENCY = _NoOpMetric()
    CONSUMER_LAG = _NoOpMetric()
    DLQ_MESSAGES = _NoOpMetric()
    EMBEDDINGS_GENERATED = _NoOpMetric()
    EMBEDDING_LATENCY = _NoOpMetric()
    SPARK_JOB_DURATION = _NoOpMetric()
    DATA_QUALITY_SCORE = _NoOpMetric()
    QUALITY_VIOLATIONS = _NoOpMetric()

    def start_http_server(*args, **kwargs):
        """prometheus_client 미설치 시 NoOp."""
        pass


def start_metrics_server(port: int = 8001):
    """메트릭 HTTP 서버를 시작한다."""
    if _HAS_PROMETHEUS:
        start_http_server(port)
