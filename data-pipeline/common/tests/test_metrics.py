"""커스텀 Prometheus 메트릭 단위 테스트."""

import sys
import unittest
from pathlib import Path

_root = str(Path(__file__).resolve().parent.parent.parent)
if _root not in sys.path:
    sys.path.insert(0, _root)


class MetricsModuleTest(unittest.TestCase):
    """메트릭 모듈의 기본 동작을 검증한다."""

    def test_모듈_import_성공(self):
        """common.metrics 모듈이 정상 import된다"""
        from common import metrics

        self.assertIsNotNone(metrics)

    def test_프로듀서_메트릭_존재(self):
        """Producer 관련 메트릭 객체가 존재한다"""
        from common.metrics import ARTICLES_PARSED, ARTICLES_PRODUCED, PRODUCER_LATENCY

        self.assertIsNotNone(ARTICLES_PARSED)
        self.assertIsNotNone(ARTICLES_PRODUCED)
        self.assertIsNotNone(PRODUCER_LATENCY)

    def test_컨슈머_메트릭_존재(self):
        """Consumer 관련 메트릭 객체가 존재한다"""
        from common.metrics import (
            CONSUMER_LAG,
            DLQ_MESSAGES,
            MESSAGES_CONSUMED,
            STORAGE_WRITE_LATENCY,
        )

        self.assertIsNotNone(MESSAGES_CONSUMED)
        self.assertIsNotNone(STORAGE_WRITE_LATENCY)
        self.assertIsNotNone(CONSUMER_LAG)
        self.assertIsNotNone(DLQ_MESSAGES)

    def test_배치_메트릭_존재(self):
        """Batch 관련 메트릭 객체가 존재한다"""
        from common.metrics import (
            EMBEDDING_LATENCY,
            EMBEDDINGS_GENERATED,
            SPARK_JOB_DURATION,
        )

        self.assertIsNotNone(EMBEDDINGS_GENERATED)
        self.assertIsNotNone(EMBEDDING_LATENCY)
        self.assertIsNotNone(SPARK_JOB_DURATION)

    def test_품질_메트릭_존재(self):
        """데이터 품질 관련 메트릭 객체가 존재한다"""
        from common.metrics import DATA_QUALITY_SCORE, QUALITY_VIOLATIONS

        self.assertIsNotNone(DATA_QUALITY_SCORE)
        self.assertIsNotNone(QUALITY_VIOLATIONS)

    def test_start_metrics_server_함수_존재(self):
        """start_metrics_server 함수가 존재한다"""
        from common.metrics import start_metrics_server

        self.assertTrue(callable(start_metrics_server))

    def test_NoOp_메트릭_안전_호출(self):
        """prometheus_client 미설치 시 NoOp 메트릭이 에러 없이 호출된다"""
        from common.metrics import _NoOpMetric

        noop = _NoOpMetric()
        # 모든 메서드가 에러 없이 호출되어야 한다
        noop.inc()
        noop.dec()
        noop.set(1.0)
        noop.observe(0.5)
        noop.labels("test", "value").inc()


if __name__ == "__main__":
    unittest.main()
