"""Prometheus 메트릭 테스트

NoOp 패턴 안전성 및 메트릭 import를 검증한다.
"""

from django.test import TestCase

from common.prometheus_metrics import (
    ANI_ACTIVE_USERS,
    ANI_API_REQUEST_DURATION,
    ANI_ARTICLES_COLLECTED,
    ANI_CHAT_SESSIONS_CREATED,
    ANI_ES_QUERY_DURATION,
    ANI_USER_INTERACTIONS,
    _HAS_PROMETHEUS,
    _NoOpMetric,
)


class PrometheusMetricsTest(TestCase):
    """Prometheus 메트릭 테스트"""

    def test_noop_labels_체이닝(self):
        """NoOp 메트릭은 labels().inc() 체이닝이 안전하다."""
        noop = _NoOpMetric()
        noop.labels(category="test", source="rss").inc()
        noop.labels(query_type="search").observe(0.5)

    def test_noop_모든_메서드(self):
        """NoOp 메트릭의 inc/dec/set/observe가 예외 없이 실행된다."""
        noop = _NoOpMetric()
        noop.inc()
        noop.dec()
        noop.set(42)
        noop.observe(1.5)

    def test_비즈니스_메트릭_import(self):
        """비즈니스 메트릭이 정상 import된다."""
        self.assertIsNotNone(ANI_ARTICLES_COLLECTED)
        self.assertIsNotNone(ANI_USER_INTERACTIONS)
        self.assertIsNotNone(ANI_CHAT_SESSIONS_CREATED)
        self.assertIsNotNone(ANI_ACTIVE_USERS)

    def test_시스템_메트릭_import(self):
        """시스템 메트릭이 정상 import된다."""
        self.assertIsNotNone(ANI_API_REQUEST_DURATION)
        self.assertIsNotNone(ANI_ES_QUERY_DURATION)
