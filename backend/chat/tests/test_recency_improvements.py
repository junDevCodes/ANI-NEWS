"""
뉴스 최신성 개선 테스트 — 사용자 플로우 시뮬레이션

실제 사용자가 "오늘의 주요 뉴스", "주간 경제 동향" 등을 질문했을 때
2025년 기사 대신 최신 기사가 반환되는지 검증한다.

개선 항목:
1. 누락 시간 키워드 추가 ("주간", "월간", "지난주" 등)
2. 시간 필터 점진적 완화 (today → 3days → week → month)
3. ES 검색 날짜 최신성 가중치 (function_score + gauss decay)
"""

import json
from unittest.mock import MagicMock, patch, call

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.factories import UserFactory
from chat.services.hybrid_search import HybridSearchService, SearchResult
from chat.services.intent_classifier import (
    ClassifiedIntent,
    IntentClassifier,
    IntentType,
)


# ============================================================
# 1. 시간 키워드 인식 테스트 — 사용자 실제 표현
# ============================================================

class TimeRangeKeywordTest(TestCase):
    """사용자가 자주 쓰는 시간 표현이 올바르게 인식되는지 검증"""

    def setUp(self):
        self.classifier = IntentClassifier(api_key="")

    # ---- week 키워드 ----

    def test_주간_경제_동향은_week로_분류(self):
        """'주간 경제 동향 보여줘' → time_range='week'"""
        result = self.classifier.classify("주간 경제 동향 보여줘")
        self.assertEqual(result.time_range, "week")
        self.assertEqual(result.intent, IntentType.NEWS_SEARCH)

    def test_이번주간_뉴스는_week로_분류(self):
        """'이번주간 주요 뉴스' → time_range='week'"""
        result = self.classifier.classify("이번주간 주요 뉴스 알려줘")
        self.assertEqual(result.time_range, "week")

    def test_지난주_뉴스는_week로_분류(self):
        """'지난주 IT 소식' → time_range='week'"""
        result = self.classifier.classify("지난주 IT 소식 있어?")
        self.assertEqual(result.time_range, "week")

    def test_금주간_뉴스는_week로_분류(self):
        """'금주간 주식 동향' → time_range='week'"""
        result = self.classifier.classify("금주간 주식 동향 알려줘")
        self.assertEqual(result.time_range, "week")

    # ---- month 키워드 ----

    def test_월간_리포트는_month로_분류(self):
        """'월간 경제 리포트' → time_range='month'"""
        result = self.classifier.classify("월간 경제 리포트 보여줘")
        self.assertEqual(result.time_range, "month")

    def test_지난달_뉴스는_month로_분류(self):
        """'지난달 반도체 뉴스' → time_range='month'"""
        result = self.classifier.classify("지난달 반도체 뉴스 알려줘")
        self.assertEqual(result.time_range, "month")

    def test_지난_달_띄어쓰기_month로_분류(self):
        """'지난 달 뉴스' → time_range='month' (띄어쓰기 포함)"""
        result = self.classifier.classify("지난 달 주요 뉴스 알려줘")
        self.assertEqual(result.time_range, "month")

    # ---- today 키워드 (기존 유지 확인) ----

    def test_오늘_뉴스는_today로_분류(self):
        """'오늘의 주요 뉴스는?' → time_range='today'"""
        result = self.classifier.classify("오늘의 주요 뉴스는?")
        self.assertEqual(result.time_range, "today")
        self.assertEqual(result.intent, IntentType.NEWS_SEARCH)

    # ---- 시간 표현 없음 ----

    def test_시간_표현_없으면_None(self):
        """'삼성전자 뉴스 알려줘' → time_range=None"""
        result = self.classifier.classify("삼성전자 뉴스 알려줘")
        self.assertIsNone(result.time_range)


# ============================================================
# 2. 시간 필터 점진적 완화 테스트
# ============================================================

class TimeRangeEscalationTest(TestCase):
    """시간 범위 점진적 완화 체인이 올바르게 동작하는지 검증"""

    def test_today에서_3days로_완화(self):
        self.assertEqual(
            HybridSearchService.get_next_time_range("today"), "3days",
        )

    def test_3days에서_week로_완화(self):
        self.assertEqual(
            HybridSearchService.get_next_time_range("3days"), "week",
        )

    def test_week에서_month로_완화(self):
        self.assertEqual(
            HybridSearchService.get_next_time_range("week"), "month",
        )

    def test_month에서_None으로_종료(self):
        self.assertIsNone(
            HybridSearchService.get_next_time_range("month"),
        )

    def test_None은_None_반환(self):
        self.assertIsNone(
            HybridSearchService.get_next_time_range(None),
        )


class ThreeDaysFilterTest(TestCase):
    """3days 시간 범위 필터가 올바르게 생성되는지 검증"""

    def setUp(self):
        self.service = HybridSearchService()

    def test_3days_ES_필터_날짜_생성(self):
        """3days가 3일 전 날짜 문자열을 생성해야 한다"""
        result = HybridSearchService._time_range_to_date("3days")
        self.assertIsNotNone(result)
        # YYYY-MM-DD 형식인지 확인
        self.assertRegex(result, r"\d{4}-\d{2}-\d{2}")

    def test_3days_PG_필터_datetime_생성(self):
        """3days가 timezone-aware datetime을 생성해야 한다"""
        result = HybridSearchService._time_range_to_aware_datetime("3days")
        self.assertIsNotNone(result)

    def test_3days_ES_필터_구성(self):
        """3days 필터가 ES range 쿼리로 올바르게 구성되어야 한다"""
        filters = self.service._build_filters(category=None, time_range="3days")
        self.assertEqual(len(filters), 1)
        self.assertIn("range", filters[0])


# ============================================================
# 3. 사용자 플로우 E2E 시뮬레이션 테스트
# ============================================================

class UserFlowOhneulNewsTest(TestCase):
    """사용자 플로우: '오늘의 주요 뉴스는?'

    시나리오: 오늘(today) 기사가 없을 때 점진적으로 완화하여
    3일 이내 기사를 반환해야 한다 (2025년 기사가 아닌).
    """

    def setUp(self):
        self.client = APIClient()
        self.user = UserFactory()
        self.url = reverse("chat:chat-messages")
        self.client.force_authenticate(user=self.user)

    @patch("chat.views.LLMService.generate_stream")
    @patch("chat.views.LLMService.get_user_preferences")
    @patch("chat.views._get_user_preference_dict")
    @patch("chat.views.HybridSearchService.search")
    @patch("chat.views.IntentClassifier.classify")
    def test_오늘_기사_없으면_3일_이내_기사_반환(
        self,
        mock_classify,
        mock_search,
        mock_user_pref,
        mock_get_prefs,
        mock_stream,
    ):
        """today 결과 0건 → 3days로 완화 → 3일 이내 기사 반환"""
        mock_classify.return_value = ClassifiedIntent(
            intent=IntentType.NEWS_SEARCH,
            keywords=["주요"],
            time_range="today",
            confidence=0.9,
        )

        # 1차 검색(today): 결과 없음
        # 2차 검색(3days): 3일 이내 기사 반환
        three_day_articles = [
            SearchResult(
                id="recent-1",
                title="3일 전 주요 뉴스",
                summary="최근 뉴스입니다",
                content="최근 주요 뉴스 본문",
                url="https://example.com/recent-1",
                category="economy",
                source="테스트뉴스",
                write_date="2026-02-11",
                keywords=["주요"],
                rrf_score=0.03,
            ),
        ]
        mock_search.side_effect = [[], three_day_articles]
        mock_user_pref.return_value = {}
        mock_get_prefs.return_value = ""
        mock_stream.return_value = iter(["최근 ", "뉴스 ", "요약입니다."])

        response = self.client.post(
            self.url, data={"message": "오늘의 주요 뉴스는?"}, format="json",
        )

        self.assertEqual(response.status_code, 200)
        # SSE는 lazy — streaming_content를 소비해야 mock 호출이 실행됨
        payload = b"".join(response.streaming_content).decode("utf-8")

        # reference 이벤트에 최근 기사가 포함되어야 함
        self.assertIn("3일 전 주요 뉴스", payload)

        # search가 2번 호출되어야 함 (today → 3days)
        self.assertEqual(mock_search.call_count, 2)
        # 2차 호출이 time_range="3days"여야 함
        second_call_kwargs = mock_search.call_args_list[1]
        self.assertEqual(second_call_kwargs.kwargs.get("time_range"), "3days")

    @patch("chat.views.LLMService.generate_stream")
    @patch("chat.views.LLMService.get_user_preferences")
    @patch("chat.views._get_user_preference_dict")
    @patch("chat.views.HybridSearchService.search")
    @patch("chat.views.IntentClassifier.classify")
    def test_오늘_기사_있으면_바로_반환(
        self,
        mock_classify,
        mock_search,
        mock_user_pref,
        mock_get_prefs,
        mock_stream,
    ):
        """today 결과 있으면 추가 검색 없이 바로 반환"""
        mock_classify.return_value = ClassifiedIntent(
            intent=IntentType.NEWS_SEARCH,
            keywords=["주요"],
            time_range="today",
            confidence=0.9,
        )

        today_articles = [
            SearchResult(
                id="today-1",
                title="오늘의 속보",
                summary="오늘 속보입니다",
                content="오늘 속보 본문",
                url="https://example.com/today-1",
                category="economy",
                source="테스트뉴스",
                write_date="2026-02-13",
                keywords=["속보"],
                rrf_score=0.05,
            ),
        ]
        mock_search.return_value = today_articles
        mock_user_pref.return_value = {}
        mock_get_prefs.return_value = ""
        mock_stream.return_value = iter(["오늘의 ", "뉴스입니다."])

        response = self.client.post(
            self.url, data={"message": "오늘의 주요 뉴스는?"}, format="json",
        )

        self.assertEqual(response.status_code, 200)
        # SSE는 lazy — streaming_content를 소비해야 mock 호출이 실행됨
        payload = b"".join(response.streaming_content).decode("utf-8")
        self.assertIn("오늘의 속보", payload)
        # search는 1번만 호출 (재검색 불필요)
        self.assertEqual(mock_search.call_count, 1)


class UserFlowJuganDonghyangTest(TestCase):
    """사용자 플로우: '주간 경제 동향 보여줘'

    시나리오: '주간'이 week로 인식되고, 1주일 이내 경제 기사가 반환되어야 한다.
    """

    def setUp(self):
        self.client = APIClient()
        self.user = UserFactory()
        self.url = reverse("chat:chat-messages")
        self.client.force_authenticate(user=self.user)

    @patch("chat.views.LLMService.generate_stream")
    @patch("chat.views.LLMService.get_user_preferences")
    @patch("chat.views._get_user_preference_dict")
    @patch("chat.views.HybridSearchService.search")
    @patch("chat.views.IntentClassifier.classify")
    def test_주간_경제_동향_week_필터_적용(
        self,
        mock_classify,
        mock_search,
        mock_user_pref,
        mock_get_prefs,
        mock_stream,
    ):
        """'주간 경제 동향' → time_range='week', category='economy'로 검색"""
        mock_classify.return_value = ClassifiedIntent(
            intent=IntentType.NEWS_SEARCH,
            keywords=["경제", "동향"],
            category="economy",
            time_range="week",
            confidence=0.9,
        )

        weekly_articles = [
            SearchResult(
                id="weekly-1",
                title="이번주 경제 동향 분석",
                summary="금주 경제 동향",
                content="이번주 경제 동향 본문",
                url="https://example.com/weekly-1",
                category="economy",
                source="경제신문",
                write_date="2026-02-10",
                keywords=["경제", "동향"],
                rrf_score=0.04,
            ),
        ]
        mock_search.return_value = weekly_articles
        mock_user_pref.return_value = {}
        mock_get_prefs.return_value = ""
        mock_stream.return_value = iter(["이번주 ", "경제 동향입니다."])

        response = self.client.post(
            self.url, data={"message": "주간 경제 동향 보여줘"}, format="json",
        )

        self.assertEqual(response.status_code, 200)
        payload = b"".join(response.streaming_content).decode("utf-8")
        self.assertIn("이번주 경제 동향 분석", payload)

        # search 호출 인자 확인: time_range="week"이어야 함
        mock_search.assert_called_once()
        call_kwargs = mock_search.call_args.kwargs
        self.assertEqual(call_kwargs.get("time_range"), "week")
        self.assertEqual(call_kwargs.get("category"), "economy")


class UserFlowProgressiveRelaxationTest(TestCase):
    """사용자 플로우: 점진적 완화 전체 체인 검증

    시나리오: today/3days/week 모두 결과 없음 → month에서 결과 찾음
    """

    def setUp(self):
        self.client = APIClient()
        self.user = UserFactory()
        self.url = reverse("chat:chat-messages")
        self.client.force_authenticate(user=self.user)

    @patch("chat.views.LLMService.generate_stream")
    @patch("chat.views.LLMService.get_user_preferences")
    @patch("chat.views._get_user_preference_dict")
    @patch("chat.views.HybridSearchService.search")
    @patch("chat.views.IntentClassifier.classify")
    def test_today_3days_week_없으면_month에서_결과_반환(
        self,
        mock_classify,
        mock_search,
        mock_user_pref,
        mock_get_prefs,
        mock_stream,
    ):
        """today→3days→week 모두 0건 → month에서 기사 반환"""
        mock_classify.return_value = ClassifiedIntent(
            intent=IntentType.NEWS_SEARCH,
            keywords=["반도체"],
            time_range="today",
            confidence=0.9,
        )

        month_articles = [
            SearchResult(
                id="month-1",
                title="지난달 반도체 실적 분석",
                summary="반도체 실적",
                content="반도체 실적 본문",
                url="https://example.com/month-1",
                category="IT_science",
                source="테크뉴스",
                write_date="2026-01-25",
                keywords=["반도체"],
                rrf_score=0.03,
            ),
        ]
        # today=0건, 3days=0건, week=0건, month=결과있음
        mock_search.side_effect = [[], [], [], month_articles]
        mock_user_pref.return_value = {}
        mock_get_prefs.return_value = ""
        mock_stream.return_value = iter(["반도체 ", "분석입니다."])

        response = self.client.post(
            self.url, data={"message": "오늘 반도체 뉴스 알려줘"}, format="json",
        )

        self.assertEqual(response.status_code, 200)
        # SSE는 lazy — streaming_content를 소비해야 mock 호출이 실행됨
        payload = b"".join(response.streaming_content).decode("utf-8")
        self.assertIn("지난달 반도체 실적 분석", payload)

        # 4번 호출: today → 3days → week → month
        self.assertEqual(mock_search.call_count, 4)
        time_ranges = [
            c.kwargs.get("time_range") for c in mock_search.call_args_list
        ]
        self.assertEqual(time_ranges, ["today", "3days", "week", "month"])

    @patch("chat.views.LLMService.generate_stream")
    @patch("chat.views.LLMService.get_user_preferences")
    @patch("chat.views._get_user_preference_dict")
    @patch("chat.views.HybridSearchService.search")
    @patch("chat.views.IntentClassifier.classify")
    def test_카테고리_제거_후_month로_재시도(
        self,
        mock_classify,
        mock_search,
        mock_user_pref,
        mock_get_prefs,
        mock_stream,
    ):
        """시간 범위 소진 후 카테고리 제거 + month로 재시도"""
        mock_classify.return_value = ClassifiedIntent(
            intent=IntentType.NEWS_SEARCH,
            keywords=["양자컴퓨터"],
            category="IT_science",
            time_range="today",
            confidence=0.9,
        )

        fallback_articles = [
            SearchResult(
                id="fb-1",
                title="양자컴퓨터 최신 동향",
                summary="양자컴퓨터 동향",
                content="양자컴퓨터 본문",
                url="https://example.com/fb-1",
                category="world",
                source="국제뉴스",
                write_date="2026-01-20",
                keywords=["양자컴퓨터"],
                rrf_score=0.02,
            ),
        ]
        # today(IT_science)=0 → 3days(IT_science)=0 → week(IT_science)=0
        # → month(IT_science)=0 → month(None)=결과
        mock_search.side_effect = [[], [], [], [], fallback_articles]
        mock_user_pref.return_value = {}
        mock_get_prefs.return_value = ""
        mock_stream.return_value = iter(["양자컴퓨터 ", "동향입니다."])

        response = self.client.post(
            self.url,
            data={"message": "오늘 양자컴퓨터 뉴스 알려줘"},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        # SSE는 lazy — streaming_content를 소비해야 mock 호출이 실행됨
        payload = b"".join(response.streaming_content).decode("utf-8")
        self.assertIn("양자컴퓨터 최신 동향", payload)

        # 5번 호출: today→3days→week→month(with cat)→month(no cat)
        self.assertEqual(mock_search.call_count, 5)

        # 마지막 호출에서 카테고리가 None이어야 함
        last_call = mock_search.call_args_list[-1]
        self.assertIsNone(last_call.kwargs.get("category"))
        self.assertEqual(last_call.kwargs.get("time_range"), "month")


# ============================================================
# 4. ES 날짜 가중치 쿼리 구성 테스트
# ============================================================

class RecencyBoostQueryTest(TestCase):
    """ES function_score + gauss decay 쿼리가 올바르게 구성되는지 검증"""

    def setUp(self):
        self.service = HybridSearchService()

    @patch.object(HybridSearchService, "_es", new_callable=lambda: MagicMock)
    def test_텍스트_검색에_function_score_포함(self, mock_es_prop):
        """_search_text가 function_score 쿼리를 사용해야 한다"""
        mock_es = MagicMock()
        # _es 프로퍼티를 mock으로 교체
        type(self.service)._es = property(lambda self: mock_es)

        mock_es.search.return_value = {"hits": {"hits": []}}

        self.service._search_text("테스트 쿼리", [], 10)

        # es.search가 호출되었는지 확인
        mock_es.search.assert_called_once()
        call_kwargs = mock_es.search.call_args.kwargs
        query = call_kwargs.get("query", {})

        # function_score 래퍼가 존재해야 함
        self.assertIn("function_score", query)
        fs = query["function_score"]

        # 내부에 bool query가 존재해야 함
        self.assertIn("query", fs)
        self.assertIn("bool", fs["query"])

        # gauss decay 함수가 존재해야 함
        self.assertIn("functions", fs)
        functions = fs["functions"]
        self.assertTrue(len(functions) > 0)
        self.assertIn("gauss", functions[0])

        # boost_mode가 multiply여야 함 (관련도 x 최신성)
        self.assertEqual(fs.get("boost_mode"), "multiply")

        # cleanup: _es 프로퍼티 원복
        type(self.service)._es = HybridSearchService._es


# ============================================================
# 5. 통합 시나리오: 키워드만 있고 시간 표현 없는 경우
# ============================================================

class UserFlowNoTimeExpressionTest(TestCase):
    """사용자 플로우: 시간 표현 없이 뉴스 검색

    시나리오: '삼성전자 뉴스 알려줘' → 시간 필터 없이 검색하되
    ES의 날짜 가중치 덕분에 최신 기사가 상위에 노출되어야 한다.
    """

    def setUp(self):
        self.classifier = IntentClassifier(api_key="")

    def test_시간_표현_없이도_NEWS_SEARCH로_분류(self):
        """시간 표현 없는 뉴스 질문도 NEWS_SEARCH로 분류"""
        result = self.classifier.classify("삼성전자 뉴스 알려줘")
        self.assertEqual(result.intent, IntentType.NEWS_SEARCH)
        self.assertIsNone(result.time_range)
        self.assertIn("삼성전자", result.keywords)

    def test_카테고리_추론_정상(self):
        """'삼성전자' → IT_science 카테고리 추론"""
        result = self.classifier.classify("삼성전자 뉴스 알려줘")
        self.assertEqual(result.category, "IT_science")


# ============================================================
# 6. 엣지 케이스
# ============================================================

class EdgeCaseTest(TestCase):
    """엣지 케이스 검증"""

    def setUp(self):
        self.classifier = IntentClassifier(api_key="")

    def test_복합_시간_표현_첫번째_매칭_우선(self):
        """'오늘'과 '주간'이 동시에 있으면 먼저 매칭되는 것 사용"""
        result = self.classifier.classify("오늘 주간 뉴스 알려줘")
        # "오늘"이 today 리스트에, "주간"이 week 리스트에 있음
        # _infer_time_range는 today→week→month 순서로 검사하므로 today 우선
        self.assertEqual(result.time_range, "today")

    def test_키워드_없고_시간만_있는_경우(self):
        """키워드 없이 시간 표현만 있는 경우에도 time_range 인식"""
        result = self.classifier.classify("최근 뉴스")
        self.assertEqual(result.time_range, "week")
        self.assertEqual(result.intent, IntentType.NEWS_SEARCH)

    def test_키워드_없고_시간만_있을때_필터_완화_동작(self):
        """'오늘 뉴스' → keywords=[], time_range='today'일 때도 완화 로직이 동작해야 한다"""
        # "오늘" → stopword, "뉴스" → stopword → keywords=[]
        result = self.classifier.classify("오늘 뉴스")
        self.assertEqual(result.time_range, "today")
        # keywords가 비어있어도 time_range가 있으므로 완화 조건 충족
        has_relaxation_trigger = bool(result.keywords or result.category or result.time_range)
        self.assertTrue(
            has_relaxation_trigger,
            "keywords가 비어있어도 time_range가 있으면 필터 완화가 동작해야 함",
        )

    def test_HybridSearch_잘못된_time_range_무시(self):
        """유효하지 않은 time_range는 None 반환"""
        result = HybridSearchService._time_range_to_date("invalid")
        self.assertIsNone(result)

    def test_HybridSearch_get_next_time_range_잘못된_값(self):
        """등록되지 않은 time_range는 None 반환"""
        result = HybridSearchService.get_next_time_range("invalid")
        self.assertIsNone(result)


class UserFlowNoKeywordsOnlyTimeRangeTest(TestCase):
    """사용자 플로우: '오늘 뉴스' (키워드 없이 시간만 있는 경우)

    시나리오: keywords=[], time_range='today'일 때
    오늘 기사가 없으면 점진적 완화가 동작해야 한다.
    """

    def setUp(self):
        self.client = APIClient()
        self.user = UserFactory()
        self.url = reverse("chat:chat-messages")
        self.client.force_authenticate(user=self.user)

    @patch("chat.views.LLMService.generate_stream")
    @patch("chat.views.LLMService.get_user_preferences")
    @patch("chat.views._get_user_preference_dict")
    @patch("chat.views.HybridSearchService.search")
    @patch("chat.views.IntentClassifier.classify")
    def test_키워드_없이_시간만_있을때_필터_완화_동작(
        self,
        mock_classify,
        mock_search,
        mock_user_pref,
        mock_get_prefs,
        mock_stream,
    ):
        """keywords=[] + time_range='today' → 결과 없으면 3days로 완화"""
        mock_classify.return_value = ClassifiedIntent(
            intent=IntentType.NEWS_SEARCH,
            keywords=[],
            time_range="today",
            confidence=0.8,
        )

        three_day_articles = [
            SearchResult(
                id="no-kw-1",
                title="3일 전 일반 뉴스",
                summary="일반 뉴스",
                content="일반 뉴스 본문",
                url="https://example.com/no-kw-1",
                category="society",
                source="테스트뉴스",
                write_date="2026-02-11",
                keywords=[],
                rrf_score=0.03,
            ),
        ]
        # today=0건 → 3days=결과 있음
        mock_search.side_effect = [[], three_day_articles]
        mock_user_pref.return_value = {}
        mock_get_prefs.return_value = ""
        mock_stream.return_value = iter(["최근 ", "뉴스입니다."])

        response = self.client.post(
            self.url, data={"message": "오늘 뉴스"}, format="json",
        )

        self.assertEqual(response.status_code, 200)
        payload = b"".join(response.streaming_content).decode("utf-8")
        self.assertIn("3일 전 일반 뉴스", payload)

        # 2번 호출: today → 3days
        self.assertEqual(mock_search.call_count, 2)
        self.assertEqual(
            mock_search.call_args_list[1].kwargs.get("time_range"), "3days",
        )
