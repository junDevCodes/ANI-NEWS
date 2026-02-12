"""Django 비즈니스/시스템 Prometheus 메트릭.

data-pipeline/common/metrics.py의 NoOp 패턴을 재사용한다.
django-prometheus가 설치되지 않은 환경에서도 안전하게 동작한다.
"""

try:
    from prometheus_client import Counter, Gauge, Histogram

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
# 비즈니스 메트릭
# ============================================================

if _HAS_PROMETHEUS:
    ANI_ARTICLES_COLLECTED = Counter(
        "ani_articles_collected_total",
        "수집된 기사 수",
        ["category", "source"],
    )
    ANI_USER_INTERACTIONS = Counter(
        "ani_user_interactions_total",
        "사용자 상호작용 수",
        ["interaction_type"],
    )
    ANI_CHAT_SESSIONS_CREATED = Counter(
        "ani_chat_sessions_created_total",
        "생성된 채팅 세션 수",
    )
    ANI_ACTIVE_USERS = Gauge(
        "ani_active_users",
        "현재 활성 사용자 수",
    )

    # ============================================================
    # 시스템 메트릭
    # ============================================================

    ANI_API_REQUEST_DURATION = Histogram(
        "ani_api_request_duration_seconds",
        "API 요청 처리 시간",
        ["method", "endpoint", "status"],
        buckets=[0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0],
    )
    ANI_ES_QUERY_DURATION = Histogram(
        "ani_es_query_duration_seconds",
        "Elasticsearch 쿼리 처리 시간",
        ["query_type"],
        buckets=[0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 5.0],
    )
else:
    ANI_ARTICLES_COLLECTED = _NoOpMetric()
    ANI_USER_INTERACTIONS = _NoOpMetric()
    ANI_CHAT_SESSIONS_CREATED = _NoOpMetric()
    ANI_ACTIVE_USERS = _NoOpMetric()
    ANI_API_REQUEST_DURATION = _NoOpMetric()
    ANI_ES_QUERY_DURATION = _NoOpMetric()
