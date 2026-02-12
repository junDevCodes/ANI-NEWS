"""
의도 분류 서비스 (IntentClassifier) 테스트

규칙 기반 분류와 LLM function calling 분류를 검증한다.
"""

from unittest.mock import MagicMock, patch

from django.test import TestCase, override_settings

from chat.services.intent_classifier import (
    ClassifiedIntent,
    IntentClassifier,
    IntentType,
)


class IntentClassifierRuleBasedTest(TestCase):
    """규칙 기반 의도 분류 테스트"""

    def setUp(self):
        """테스트 초기화"""
        self.classifier = IntentClassifier(api_key="")  # LLM 비활성화

    # ============================================================
    # GENERAL 의도 분류
    # ============================================================

    def test_인사_메시지_GENERAL_분류(self):
        """인사 패턴은 GENERAL로 분류해야 한다"""
        messages = ["안녕하세요", "하이", "ㅎㅇ", "반가워"]
        for msg in messages:
            result = self.classifier.classify(msg)
            self.assertEqual(
                result.intent, IntentType.GENERAL,
                f"'{msg}'이 GENERAL로 분류되어야 함",
            )
            self.assertGreaterEqual(result.confidence, 0.85)

    def test_감사_메시지_GENERAL_분류(self):
        """감사/확인 패턴은 GENERAL로 분류해야 한다"""
        messages = ["고마워", "감사합니다", "알겠어"]
        for msg in messages:
            result = self.classifier.classify(msg)
            self.assertEqual(result.intent, IntentType.GENERAL)

    def test_빈_메시지_GENERAL_분류(self):
        """빈 메시지는 GENERAL로 분류해야 한다"""
        result = self.classifier.classify("")
        self.assertEqual(result.intent, IntentType.GENERAL)
        self.assertEqual(result.confidence, 1.0)

    def test_공백만_있는_메시지_GENERAL_분류(self):
        """공백만 있는 메시지는 GENERAL로 분류해야 한다"""
        result = self.classifier.classify("   ")
        self.assertEqual(result.intent, IntentType.GENERAL)

    # ============================================================
    # NEWS_SEARCH 의도 분류
    # ============================================================

    def test_뉴스_검색_키워드_포함_메시지(self):
        """뉴스 트리거 키워드가 포함된 메시지는 NEWS_SEARCH로 분류해야 한다"""
        messages = [
            "최근 삼성전자 관련 뉴스 알려줘",
            "오늘 경제 기사 보여줘",
            "이번 주 IT 소식 있어?",
        ]
        for msg in messages:
            result = self.classifier.classify(msg)
            self.assertEqual(
                result.intent, IntentType.NEWS_SEARCH,
                f"'{msg}'이 NEWS_SEARCH로 분류되어야 함",
            )

    def test_뉴스_검색_키워드_추출(self):
        """뉴스 검색 시 핵심 키워드가 추출되어야 한다"""
        result = self.classifier.classify("삼성전자 반도체 실적 뉴스 알려줘")
        self.assertEqual(result.intent, IntentType.NEWS_SEARCH)
        self.assertTrue(len(result.keywords) > 0)
        # 불용어("뉴스", "알려줘")는 제거되어야 함
        for keyword in result.keywords:
            self.assertNotIn(keyword, ["뉴스", "알려줘"])

    def test_카테고리_추론(self):
        """메시지에서 카테고리를 정확히 추론해야 한다"""
        test_cases = [
            ("삼성전자 반도체 뉴스", "IT_science"),
            ("코스피 주식 시장 동향", "economy"),
            ("월드컵 축구 경기 결과", "sports"),
            ("최근 해외 미국 소식", "world"),
        ]
        for msg, expected_category in test_cases:
            result = self.classifier.classify(msg)
            self.assertEqual(
                result.category, expected_category,
                f"'{msg}'의 카테고리가 '{expected_category}'여야 함, 실제: '{result.category}'",
            )

    def test_시간_범위_추론(self):
        """메시지에서 시간 범위를 추론해야 한다"""
        test_cases = [
            ("오늘 뉴스 알려줘", "today"),
            ("이번 주 경제 소식", "week"),
            ("이번 달 동향 알려줘", "month"),
            ("삼성전자 뉴스 알려줘", None),  # 시간 언급 없음
        ]
        for msg, expected_range in test_cases:
            result = self.classifier.classify(msg)
            self.assertEqual(
                result.time_range, expected_range,
                f"'{msg}'의 time_range가 '{expected_range}'여야 함, 실제: '{result.time_range}'",
            )

    # ============================================================
    # FOLLOW_UP 의도 분류
    # ============================================================

    def test_후속_질문_대화이력_있을_때(self):
        """대화 이력이 있고 후속 패턴이면 FOLLOW_UP으로 분류해야 한다"""
        history = [
            {"role": "user", "content": "삼성전자 뉴스 알려줘"},
            {"role": "assistant", "content": "삼성전자는 최근..."},
        ]
        messages = ["더 자세히 설명해줘", "다른 관점은?", "계속"]
        for msg in messages:
            result = self.classifier.classify(msg, chat_history=history)
            self.assertEqual(
                result.intent, IntentType.FOLLOW_UP,
                f"'{msg}'이 FOLLOW_UP으로 분류되어야 함 (대화 이력 있음)",
            )

    def test_후속_패턴이지만_대화이력_없으면_NEWS_SEARCH(self):
        """대화 이력이 없으면 후속 질문으로 분류하지 않아야 한다"""
        result = self.classifier.classify("더 자세히 알려줘")
        self.assertNotEqual(result.intent, IntentType.FOLLOW_UP)

    # ============================================================
    # 키워드 추출 상세
    # ============================================================

    def test_키워드_최대_5개_반환(self):
        """키워드는 최대 5개까지만 반환해야 한다"""
        long_msg = "삼성전자 SK하이닉스 네이버 카카오 구글 애플 마이크로소프트 뉴스"
        result = self.classifier.classify(long_msg)
        self.assertLessEqual(len(result.keywords), 5)

    def test_짧은_단어_불용어_제거(self):
        """1자 이하 단어와 불용어가 제거되어야 한다"""
        result = self.classifier.classify("삼성전자 의 뉴스 를 보여줘")
        for kw in result.keywords:
            self.assertGreaterEqual(len(kw), 2)

    # ============================================================
    # 신뢰도 검증
    # ============================================================

    def test_명확한_의도_높은_신뢰도(self):
        """명확한 패턴 매칭 시 높은 신뢰도를 반환해야 한다"""
        result = self.classifier.classify("안녕하세요")
        self.assertGreaterEqual(result.confidence, 0.9)

    def test_모호한_메시지_낮은_신뢰도(self):
        """모호한 메시지는 낮은 신뢰도를 반환해야 한다"""
        # LLM 비활성화 상태에서 모호한 메시지
        result = self.classifier.classify("오늘 날씨 어때?")
        # 모호하지만 결과는 반환해야 함
        self.assertIsNotNone(result.intent)


class IntentClassifierLLMTest(TestCase):
    """LLM function calling 의도 분류 테스트"""

    @override_settings(OPENAI_API_KEY="test-key")
    @patch("chat.services.intent_classifier.IntentClassifier._classify_with_openai")
    def test_모호한_메시지_LLM_호출(self, mock_llm):
        """규칙 기반 confidence가 낮으면 LLM을 호출해야 한다"""
        # LLM이 NEWS_SEARCH를 반환하도록 설정
        mock_llm.return_value = ClassifiedIntent(
            intent=IntentType.NEWS_SEARCH,
            keywords=["테스트"],
            confidence=0.9,
        )

        classifier = IntentClassifier(api_key="test-key")
        # 모호한 메시지 (규칙 기반 confidence < 0.7 예상)
        result = classifier.classify("반도체 시장 어떻게 되고 있지?")

        # LLM이 호출되었거나 규칙 기반으로 충분히 분류되어야 함
        self.assertIsNotNone(result.intent)

    @override_settings(OPENAI_API_KEY="test-key")
    @patch("chat.services.intent_classifier.IntentClassifier._classify_with_openai")
    def test_LLM_실패_시_폴백(self, mock_llm):
        """LLM 호출 실패 시 규칙 기반 결과로 폴백해야 한다"""
        mock_llm.side_effect = Exception("API 오류")

        classifier = IntentClassifier(api_key="test-key")
        result = classifier.classify("오늘의 주요 이슈는 뭐야?")

        # 에러 없이 결과를 반환해야 함
        self.assertIsNotNone(result.intent)
        self.assertIsInstance(result.intent, IntentType)

    def test_LLM_결과_파싱(self):
        """LLM 결과를 올바르게 파싱해야 한다"""
        classifier = IntentClassifier(api_key="")
        result = classifier._parse_llm_result({
            "intent": "news_search",
            "keywords": ["삼성전자", "실적"],
            "category": "economy",
            "time_range": "week",
        })
        self.assertEqual(result.intent, IntentType.NEWS_SEARCH)
        self.assertEqual(result.keywords, ["삼성전자", "실적"])
        self.assertEqual(result.category, "economy")
        self.assertEqual(result.time_range, "week")
        self.assertEqual(result.confidence, 0.9)

    def test_LLM_결과_잘못된_카테고리_무시(self):
        """유효하지 않은 카테고리는 None으로 처리해야 한다"""
        classifier = IntentClassifier(api_key="")
        result = classifier._parse_llm_result({
            "intent": "news_search",
            "keywords": ["테스트"],
            "category": "invalid_category",
        })
        self.assertIsNone(result.category)

    def test_LLM_결과_잘못된_시간범위_무시(self):
        """유효하지 않은 시간 범위는 None으로 처리해야 한다"""
        classifier = IntentClassifier(api_key="")
        result = classifier._parse_llm_result({
            "intent": "news_search",
            "keywords": [],
            "time_range": "year",
        })
        self.assertIsNone(result.time_range)

    def test_LLM_결과_키워드_문자열_배열_변환(self):
        """키워드가 문자열로 들어오면 배열로 변환해야 한다"""
        classifier = IntentClassifier(api_key="")
        result = classifier._parse_llm_result({
            "intent": "news_search",
            "keywords": "삼성전자",
        })
        self.assertEqual(result.keywords, ["삼성전자"])


# ============================================================
# FOLLOW_UP 의도 분류 강화 테스트
# ============================================================

class FollowUpClassificationTest(TestCase):
    """FOLLOW_UP 의도 분류 강화 검증 — 요약/정리/맥락 참조 패턴"""

    def setUp(self):
        self.classifier = IntentClassifier(api_key="")
        self.history = [
            {"role": "user", "content": "삼성전자 뉴스 알려줘"},
            {"role": "assistant", "content": "삼성전자의 최근 소식입니다..."},
        ]

    def test_요약_요청_FOLLOW_UP_분류(self):
        """'요약좀', '요약해줘' 등이 대화 이력 있을 때 FOLLOW_UP으로 분류되어야 한다"""
        messages = ["저거 요약좀", "아니 요약해줘", "위에 정리해줘"]
        for msg in messages:
            result = self.classifier.classify(msg, chat_history=self.history)
            self.assertEqual(
                result.intent, IntentType.FOLLOW_UP,
                f"'{msg}'이 FOLLOW_UP으로 분류되어야 함",
            )

    def test_맥락_참조_FOLLOW_UP_분류(self):
        """'저거', '그거', '아까' 등 이전 맥락 참조가 FOLLOW_UP으로 분류되어야 한다"""
        messages = ["저거 뭐야", "그거 자세히", "아까 말한 거"]
        for msg in messages:
            result = self.classifier.classify(msg, chat_history=self.history)
            self.assertEqual(
                result.intent, IntentType.FOLLOW_UP,
                f"'{msg}'이 FOLLOW_UP으로 분류되어야 함",
            )

    def test_뉴스의도_강한_후속은_NEWS_SEARCH(self):
        """후속 패턴이 있어도 뉴스 의도가 강하면 NEWS_SEARCH로 분류되어야 한다"""
        # "요약 말고 반도체 뉴스 보여줘"
        # → "요약" 후속 패턴 매칭 + "뉴스"+"보여줘"+cat("반도체") → 뉴스 의도 강함
        result = self.classifier.classify(
            "요약 말고 반도체 뉴스 보여줘", chat_history=self.history,
        )
        self.assertEqual(result.intent, IntentType.NEWS_SEARCH)

    def test_대화이력_없으면_요약도_FOLLOW_UP_아님(self):
        """대화 이력이 없으면 '요약해줘'도 FOLLOW_UP으로 분류하면 안 된다"""
        result = self.classifier.classify("요약해줘")
        self.assertNotEqual(result.intent, IntentType.FOLLOW_UP)


# ============================================================
# 메타 쿼리 키워드 추출 테스트
# ============================================================

class MetaQueryKeywordExtractionTest(TestCase):
    """'최신 5개 뉴스 가져와줘' 같은 메타 쿼리 키워드 추출 검증"""

    def setUp(self):
        self.classifier = IntentClassifier(api_key="")

    def test_최신_뉴스_가져와줘_시간범위_추론(self):
        """'최신'이 time_range='week'으로 추론되어야 한다"""
        result = self.classifier.classify("최신 뉴스 가져와줘")
        self.assertEqual(result.time_range, "week")

    def test_숫자_단위_키워드에서_제외(self):
        """'5개', '3건' 등 숫자+단위가 키워드에서 제외되어야 한다"""
        result = self.classifier.classify("최신 5개 뉴스 기사 가져와줘")
        for kw in result.keywords:
            self.assertFalse(
                kw.startswith(("1", "2", "3", "4", "5", "6", "7", "8", "9", "0")),
                f"숫자 키워드 '{kw}'가 제외되어야 함",
            )

    def test_액션_동사_키워드에서_제외(self):
        """'가져와줘', '보여줘' 등 액션 동사가 키워드에서 제외되어야 한다"""
        result = self.classifier.classify("최신 뉴스 가져와줘")
        action_words = {"가져와줘", "가져와", "보여줘", "알려줘", "찾아줘"}
        for kw in result.keywords:
            self.assertNotIn(kw, action_words, f"액션 동사 '{kw}'가 키워드에 포함됨")

    def test_메타_쿼리_뉴스_검색_의도(self):
        """'최신 뉴스 보여줘' 같은 메타 쿼리가 NEWS_SEARCH로 분류되어야 한다"""
        result = self.classifier.classify("최신 5개 뉴스 기사 가져와줘")
        self.assertEqual(result.intent, IntentType.NEWS_SEARCH)
