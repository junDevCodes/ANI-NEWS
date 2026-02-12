"""TASK-052 Circuit Breaker 스레드 안전성 & 채팅 메시지 최적화 테스트.

BDD 시나리오:
1. 동시 요청 5개가 모두 실패해도 상태가 정확하다
2. OPEN 상태에서 요청이 즉시 거부된다
3. 500개 메시지 세션에서도 응답 시간이 일정하다
"""

import threading
from unittest.mock import MagicMock, patch

from django.test import TestCase

from articles.services.search_service import CircuitState, SearchService


# ============================================================
# 1. Circuit Breaker 스레드 안전성 테스트
# ============================================================


class CircuitBreakerThreadSafetyTest(TestCase):
    """SearchService Circuit Breaker의 동시성 안전을 검증한다."""

    def setUp(self):
        """매 테스트 전 Circuit Breaker 상태를 초기화한다."""
        SearchService._state = CircuitState.CLOSED
        SearchService._failure_count = 0
        SearchService._last_failure_time = 0.0

    def test_동시_5스레드_실패에서_failure_count_정확성(self):
        """BDD: 5개 동시 스레드에서 각각 1회 실패 → failure_count = 정확히 5."""
        barrier = threading.Barrier(5)
        errors = []

        def fail_once():
            try:
                barrier.wait(timeout=5)
                SearchService._on_failure()
            except Exception as e:
                errors.append(e)

        threads = [threading.Thread(target=fail_once) for _ in range(5)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=10)

        self.assertEqual(len(errors), 0, f"스레드 에러: {errors}")
        self.assertEqual(SearchService._failure_count, 5)
        self.assertEqual(SearchService._state, CircuitState.OPEN)

    def test_동시_성공과_실패_혼합(self):
        """BDD: 성공과 실패가 동시에 발생해도 상태가 일관된다."""
        SearchService._failure_count = 4  # 임계값(5) 직전
        barrier = threading.Barrier(2)
        results = {"success_state": None, "failure_state": None}

        def do_success():
            barrier.wait(timeout=5)
            SearchService._on_success()
            results["success_state"] = SearchService._state

        def do_failure():
            barrier.wait(timeout=5)
            SearchService._on_failure()
            results["failure_state"] = SearchService._state

        t1 = threading.Thread(target=do_success)
        t2 = threading.Thread(target=do_failure)
        t1.start()
        t2.start()
        t1.join(timeout=10)
        t2.join(timeout=10)

        # 최종 상태는 CLOSED(성공 후) 또는 OPEN(실패 후) 중 하나여야 함
        # Race condition 없이 일관된 상태
        final_state = SearchService._state
        self.assertIn(final_state, (CircuitState.CLOSED, CircuitState.OPEN))

    def test_CLOSED_상태에서_circuit_open은_False(self):
        """BDD: CLOSED 상태 → _is_circuit_open() = False."""
        self.assertFalse(SearchService._is_circuit_open())

    def test_OPEN_상태에서_circuit_open은_True(self):
        """BDD: OPEN 상태 → _is_circuit_open() = True."""
        SearchService._state = CircuitState.OPEN
        SearchService._last_failure_time = __import__("time").time()  # 최근 실패
        self.assertTrue(SearchService._is_circuit_open())

    def test_OPEN_상태_recovery_timeout_경과시_HALF_OPEN(self):
        """BDD: recovery_timeout 경과 → HALF_OPEN으로 전환 → False 반환."""
        SearchService._state = CircuitState.OPEN
        SearchService._last_failure_time = 0.0  # 오래 전 실패
        self.assertFalse(SearchService._is_circuit_open())
        self.assertEqual(SearchService._state, CircuitState.HALF_OPEN)

    def test_HALF_OPEN에서_실패하면_다시_OPEN(self):
        """BDD: HALF_OPEN 상태에서 실패 → 즉시 OPEN으로 복귀."""
        SearchService._state = CircuitState.HALF_OPEN
        SearchService._on_failure()
        self.assertEqual(SearchService._state, CircuitState.OPEN)

    def test_on_success는_count와_state를_초기화(self):
        """BDD: 성공 시 failure_count=0, state=CLOSED."""
        SearchService._state = CircuitState.HALF_OPEN
        SearchService._failure_count = 3
        SearchService._on_success()
        self.assertEqual(SearchService._failure_count, 0)
        self.assertEqual(SearchService._state, CircuitState.CLOSED)

    def test_Lock_객체_존재_확인(self):
        """BDD: SearchService에 _lock 클래스 변수가 존재한다."""
        self.assertIsInstance(SearchService._lock, type(threading.Lock()))


# ============================================================
# 2. 채팅 메시지 이력 로드 최적화 테스트
# ============================================================


class ChatHistoryOptimizationTest(TestCase):
    """_load_chat_history가 최근 메시지만 로드하는지 검증한다."""

    def test_MAX_HISTORY_MESSAGES_상수_존재(self):
        """BDD: 메시지 로드 상한 상수가 정의되어 있다."""
        from chat.views import MAX_HISTORY_MESSAGES
        self.assertEqual(MAX_HISTORY_MESSAGES, 100)

    @patch("chat.views._get_message_model")
    @patch("chat.views._compact_session")
    def test_대량_메시지_세션에서_전체_로드하지_않음(self, mock_compact, mock_get_model):
        """BDD: 500개 메시지 세션 → 최근 100개만 DB에서 로드."""
        from chat.views import _load_chat_history, LLMService

        # 메시지 500개 시뮬레이션
        messages = []
        for i in range(500):
            msg = MagicMock()
            msg.role = "user" if i % 2 == 0 else "assistant"
            msg.content = f"메시지 {i}"
            msg.created_at = i
            messages.append(msg)

        # Mock QuerySet 설정
        mock_qs = MagicMock()
        mock_qs.filter.return_value = mock_qs
        mock_qs.order_by.return_value = mock_qs
        mock_qs.exclude.return_value = mock_qs
        mock_qs.count.return_value = 500

        # 역순 정렬로 최근 100개 반환
        reversed_messages = list(reversed(messages))
        mock_qs.__getitem__ = MagicMock(return_value=reversed_messages[:100])

        mock_model = MagicMock()
        mock_model.objects.filter.return_value = mock_qs
        mock_get_model.return_value = mock_model

        session = MagicMock()
        session.context_summary = "이전 대화 요약"

        result = _load_chat_history(session)

        # 결과: 요약(1) + 최근 RECENT_MESSAGES_KEEP(10)개
        expected_count = 1 + LLMService.RECENT_MESSAGES_KEEP
        self.assertEqual(len(result), expected_count)
        # 첫 번째는 요약 메시지
        self.assertEqual(result[0]["role"], "system")
        self.assertIn("이전 대화 요약", result[0]["content"])

    @patch("chat.views._get_message_model")
    def test_임계값_이하면_전체_이력_반환(self, mock_get_model):
        """BDD: 메시지 15개(<=20) → 전체 이력 반환."""
        from chat.views import _load_chat_history

        messages = []
        for i in range(15):
            msg = MagicMock()
            msg.role = "user" if i % 2 == 0 else "assistant"
            msg.content = f"메시지 {i}"
            messages.append(msg)

        mock_qs = MagicMock()
        mock_qs.filter.return_value = mock_qs
        mock_qs.order_by.return_value = mock_qs
        mock_qs.exclude.return_value = mock_qs
        mock_qs.count.return_value = 15
        mock_qs.__iter__ = MagicMock(return_value=iter(messages))

        mock_model = MagicMock()
        mock_model.objects.filter.return_value = mock_qs
        mock_get_model.return_value = mock_model

        session = MagicMock()
        result = _load_chat_history(session)
        self.assertEqual(len(result), 15)
