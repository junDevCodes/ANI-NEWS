"""
RAG 파이프라인 통합 테스트

의도 분류 → 하이브리드 검색 → 기사 랭킹 → 프롬프트 빌드 → LLM 응답 생성
전체 파이프라인이 올바르게 연결되는지 검증한다.
"""

from unittest.mock import MagicMock, patch

from django.test import TestCase, override_settings
from django.utils import timezone

from chat.services.article_ranker import ArticleRanker, RankedArticle
from chat.services.hybrid_search import HybridSearchService, SearchResult
from chat.services.intent_classifier import ClassifiedIntent, IntentClassifier, IntentType
from chat.services.rag_prompt_builder import RAGPromptBuilder


# ============================================================
# 테스트 헬퍼: ES mock 응답 생성
# ============================================================

def _make_es_hit(doc_id, title, score, category="economy", **kwargs):
    """ES 검색 hit 헬퍼"""
    return {
        "_id": doc_id,
        "_score": score,
        "_source": {
            "title": title,
            "summary": kwargs.get("summary", f"{title} 요약"),
            "content": kwargs.get("content", f"{title} 본문 내용 " * 30),
            "url": kwargs.get("url", f"https://news.example.com/{doc_id}"),
            "category_name": category,
            "source_name": kwargs.get("source_name", "테스트뉴스"),
            "write_date": kwargs.get("write_date", timezone.now().strftime("%Y-%m-%d")),
            "keywords": kwargs.get("keywords", [title.split()[0]]),
            "image_url": "",
        },
        "highlight": {},
    }


# ============================================================
# 전체 파이프라인 통합 테스트 (E2E)
# ============================================================

class RAGPipelineEndToEndTest(TestCase):
    """의도 분류 → 검색 → 랭킹 → 프롬프트 빌드 전체 파이프라인 테스트"""

    def test_뉴스_검색_파이프라인_전체_흐름(self):
        """뉴스 검색 의도 메시지가 전체 RAG 파이프라인을 거쳐 프롬프트를 생성해야 한다"""
        message = "삼성전자 반도체 실적 뉴스 알려줘"

        # 1단계: 의도 분류
        classifier = IntentClassifier(api_key="")
        intent = classifier.classify(message)

        self.assertEqual(intent.intent, IntentType.NEWS_SEARCH)
        self.assertTrue(len(intent.keywords) > 0)

        # 2단계: 하이브리드 검색 (mock)
        mock_text_results = [
            _make_es_hit("1", "삼성전자 1분기 실적", 10.0, "economy"),
            _make_es_hit("2", "SK하이닉스 반도체 호황", 8.0, "IT_science"),
            _make_es_hit("3", "반도체 수출 증가 추세", 6.0, "economy"),
        ]

        service = HybridSearchService()
        fused = service._fuse_scores_rrf(mock_text_results, [])

        self.assertGreater(len(fused), 0)

        # 3단계: 기사 랭킹
        ranker = ArticleRanker()
        ranked = ranker.rank(fused, top_n=3)

        self.assertEqual(len(ranked), 3)
        self.assertIsInstance(ranked[0], RankedArticle)
        self.assertEqual(ranked[0].rank, 1)

        # 4단계: RAG 프롬프트 빌드
        builder = RAGPromptBuilder()
        prompt = builder.build(
            ranked,
            message,
            intent,
            user_preferences="선호 카테고리=경제",
        )

        self.assertIn("[1]", prompt)
        self.assertIn("삼성전자", prompt)
        self.assertIn("인용", prompt)
        self.assertIn("경제", prompt)

    def test_일반_대화_파이프라인_검색_건너뜀(self):
        """일반 대화 의도는 검색을 건너뛰고 일반 프롬프트를 생성해야 한다"""
        message = "안녕하세요"

        # 1단계: 의도 분류
        classifier = IntentClassifier(api_key="")
        intent = classifier.classify(message)

        self.assertEqual(intent.intent, IntentType.GENERAL)

        # GENERAL이면 검색 없이 바로 프롬프트
        builder = RAGPromptBuilder()
        prompt = builder.build([], message, intent)

        self.assertNotIn("[1]", prompt)
        self.assertIn("어시스턴트", prompt)

    def test_후속_질문_파이프라인(self):
        """후속 질문은 대화 이력과 함께 처리되어야 한다"""
        history = [
            {"role": "user", "content": "삼성전자 뉴스 알려줘"},
            {"role": "assistant", "content": "삼성전자의 최근 소식을 알려드리겠습니다..."},
        ]

        # 의도 분류: FOLLOW_UP
        classifier = IntentClassifier(api_key="")
        intent = classifier.classify("더 자세히 알려줘", chat_history=history)

        self.assertEqual(intent.intent, IntentType.FOLLOW_UP)

        # 프롬프트 빌드: 후속 질문용
        builder = RAGPromptBuilder()
        prompt = builder.build([], "더 자세히 알려줘", intent)

        self.assertTrue(
            "이전" in prompt or "추가" in prompt or "보충" in prompt,
            "후속 질문 프롬프트에 맥락 참조 지시가 포함되어야 함",
        )


# ============================================================
# 파이프라인 단계별 연결 검증
# ============================================================

class PipelineConnectionTest(TestCase):
    """각 파이프라인 단계의 출력이 다음 단계의 입력과 호환되는지 검증"""

    def test_IntentClassifier_출력이_HybridSearch_입력과_호환(self):
        """IntentClassifier의 keywords가 HybridSearchService.search()에 사용 가능해야 한다"""
        classifier = IntentClassifier(api_key="")
        intent = classifier.classify("경제 뉴스 알려줘")

        # keywords는 HybridSearchService.search()의 keywords 파라미터에 전달됨
        self.assertIsInstance(intent.keywords, list)
        # category는 문자열 또는 None
        self.assertTrue(intent.category is None or isinstance(intent.category, str))
        # time_range는 문자열 또는 None
        self.assertTrue(intent.time_range is None or isinstance(intent.time_range, str))

    def test_HybridSearch_출력이_ArticleRanker_입력과_호환(self):
        """HybridSearchService의 SearchResult가 ArticleRanker.rank()에 사용 가능해야 한다"""
        result = SearchResult(
            id="test",
            title="테스트",
            summary="요약",
            content="본문",
            url="https://example.com",
            category="economy",
            source="출처",
            write_date="2026-02-11",
            keywords=["테스트"],
            rrf_score=0.03,
        )

        ranker = ArticleRanker()
        ranked = ranker.rank([result], top_n=1)

        self.assertEqual(len(ranked), 1)
        self.assertIsInstance(ranked[0], RankedArticle)

    def test_ArticleRanker_출력이_RAGPromptBuilder_입력과_호환(self):
        """ArticleRanker의 RankedArticle이 RAGPromptBuilder.build()에 사용 가능해야 한다"""
        article = SearchResult(
            id="test", title="테스트 기사", summary="요약",
            content="본문", url="https://example.com",
            category="economy", source="출처",
            write_date="2026-02-11", keywords=["테스트"],
        )
        ranked = RankedArticle(
            article=article, rank=1, final_score=0.8,
        )
        intent = ClassifiedIntent(
            intent=IntentType.NEWS_SEARCH,
            keywords=["테스트"],
            confidence=0.9,
        )

        builder = RAGPromptBuilder()
        prompt = builder.build([ranked], "테스트 질문", intent)

        self.assertIn("[1]", prompt)
        self.assertIn("테스트 기사", prompt)

    def test_RAGPromptBuilder_출력이_LLMService_입력과_호환(self):
        """RAGPromptBuilder의 프롬프트가 LLMService.generate_stream()의 system_prompt_override에 사용 가능해야 한다"""
        intent = ClassifiedIntent(
            intent=IntentType.GENERAL, keywords=[], confidence=0.95,
        )
        builder = RAGPromptBuilder()
        prompt = builder.build([], "안녕하세요", intent)

        # system_prompt_override는 문자열
        self.assertIsInstance(prompt, str)
        self.assertGreater(len(prompt), 0)


# ============================================================
# 에러 전파 방지 테스트
# ============================================================

class ErrorIsolationTest(TestCase):
    """파이프라인 각 단계의 에러가 전체 플로우를 크래시하지 않는지 검증"""

    def test_의도_분류_실패_시_기본값_반환(self):
        """의도 분류에 예외 발생해도 결과를 반환해야 한다"""
        classifier = IntentClassifier(api_key="")
        # 빈 문자열은 예외 없이 GENERAL 반환
        result = classifier.classify("")
        self.assertEqual(result.intent, IntentType.GENERAL)

    def test_검색_실패_시_빈_결과_반환(self):
        """검색 실패 시 빈 리스트를 반환해야 한다"""
        service = HybridSearchService()
        results = service.search(keywords=None)
        self.assertEqual(results, [])

    def test_빈_검색_결과로_랭킹_시_빈_리스트(self):
        """빈 검색 결과로 랭킹하면 빈 리스트를 반환해야 한다"""
        ranker = ArticleRanker()
        ranked = ranker.rank([], top_n=5)
        self.assertEqual(ranked, [])

    def test_빈_기사로_프롬프트_빌드_시_일반_프롬프트(self):
        """빈 기사 목록으로 빌드하면 일반 대화 프롬프트를 반환해야 한다"""
        builder = RAGPromptBuilder()
        intent = ClassifiedIntent(
            intent=IntentType.NEWS_SEARCH,
            keywords=["테스트"],
            confidence=0.9,
        )
        prompt = builder.build([], "테스트", intent)

        self.assertIsInstance(prompt, str)
        self.assertGreater(len(prompt), 0)
        self.assertNotIn("[1]", prompt)

    @patch.object(HybridSearchService, "_search_text")
    @patch.object(HybridSearchService, "_generate_query_embedding")
    def test_검색_예외_시_프롬프트_빌드까지_진행(self, mock_embed, mock_search):
        """검색에서 예외가 발생해도 프롬프트 빌드까지 진행해야 한다"""
        mock_embed.return_value = None
        mock_search.side_effect = Exception("ES 연결 실패")

        message = "삼성전자 뉴스 알려줘"

        # 의도 분류는 정상
        classifier = IntentClassifier(api_key="")
        intent = classifier.classify(message)

        # 검색 실패 → 빈 결과
        service = HybridSearchService()
        results = service.search(keywords=intent.keywords)
        self.assertEqual(results, [])

        # 빈 결과로 프롬프트 빌드 → 일반 프롬프트
        builder = RAGPromptBuilder()
        prompt = builder.build([], message, intent)

        self.assertIsInstance(prompt, str)
        self.assertGreater(len(prompt), 0)


# ============================================================
# SSE 이벤트 시퀀스 검증
# ============================================================

class SSEEventSequenceTest(TestCase):
    """ChatMessageView가 올바른 SSE 이벤트 순서를 전송하는지 검증"""

    def setUp(self):
        """테스트 준비"""
        from articles.factories import UserFactory
        from rest_framework.test import APIClient

        self.user = UserFactory()
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    @patch("chat.views.LLMService.generate_stream")
    @patch("chat.views.LLMService.get_user_preferences")
    @patch("chat.views.HybridSearchService.search")
    def test_뉴스_검색_SSE_이벤트_시퀀스(
        self, mock_search, mock_pref, mock_llm
    ):
        """뉴스 검색 시 status → reference → token → done 순서로 이벤트가 발생해야 한다"""
        from django.urls import reverse

        # mock 설정
        mock_search.return_value = [
            SearchResult(
                id="1", title="테스트 기사", summary="요약",
                content="본문", url="https://example.com/1",
                category="economy", source="뉴스", write_date="2026-02-11",
                keywords=["테스트"], rrf_score=0.03,
            ),
        ]
        mock_pref.return_value = "선호=없음"
        mock_llm.return_value = iter(["테스트 ", "응답입니다."])

        response = self.client.post(
            reverse("chat:chat-messages"),
            data={"message": "경제 뉴스 알려줘"},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        payload = b"".join(response.streaming_content).decode("utf-8")

        # 이벤트 순서 검증
        events = []
        for line in payload.split("\n"):
            if line.startswith("event: "):
                events.append(line.replace("event: ", ""))

        # 최소한 다음 이벤트가 포함되어야 함
        self.assertIn("ack", events)
        self.assertIn("status", events)
        self.assertIn("done", events)

        # ack은 첫 번째
        self.assertEqual(events[0], "ack")

        # done은 마지막
        self.assertEqual(events[-1], "done")

    @patch("chat.views.LLMService.generate_stream")
    @patch("chat.views.LLMService.get_user_preferences")
    @patch.object(HybridSearchService, "get_last_search_meta")
    @patch.object(HybridSearchService, "search")
    def test_뉴스_검색_벡터_fallback_notice_이벤트(
        self, mock_search, mock_meta, mock_pref, mock_llm
    ):
        """텍스트 실패 + 벡터 fallback 상황에서 status notice가 포함되어야 한다."""
        from django.urls import reverse

        mock_search.return_value = [
            SearchResult(
                id="1", title="유사 기사", summary="요약",
                content="본문", url="https://example.com/1",
                category="economy", source="뉴스", write_date="2026-02-11",
                keywords=["유사"], rrf_score=0.03,
            ),
        ]
        mock_meta.return_value = {
            "text_failed": True,
            "vector_failed": False,
            "used_vector_fallback": True,
            "notice_message": "일치하는 항목이 없습니다. 검색 결과와 비슷한 항목을 보여드리겠습니다.",
        }
        mock_pref.return_value = "선호=없음"
        mock_llm.return_value = iter(["유사 기사 안내 응답"])

        response = self.client.post(
            reverse("chat:chat-messages"),
            data={"message": "경제 뉴스 알려줘"},
            format="json",
        )

        payload = b"".join(response.streaming_content).decode("utf-8")
        self.assertIn('"step": "articles_found"', payload)
        self.assertIn(
            "일치하는 항목이 없습니다. 검색 결과와 비슷한 항목을 보여드리겠습니다.",
            payload,
        )

    @patch("chat.views.LLMService.generate_stream")
    @patch("chat.views.LLMService.get_user_preferences")
    def test_일반_대화_SSE_status_이벤트(self, mock_pref, mock_llm):
        """일반 대화 시에도 status 이벤트가 발생해야 한다"""
        from django.urls import reverse

        mock_pref.return_value = ""
        mock_llm.return_value = iter(["안녕하세요!"])

        response = self.client.post(
            reverse("chat:chat-messages"),
            data={"message": "안녕"},
            format="json",
        )

        payload = b"".join(response.streaming_content).decode("utf-8")

        # intent_analysis와 generating status가 포함되어야 함
        self.assertIn('"step": "intent_analysis"', payload)
        self.assertIn('"step": "generating"', payload)

    @patch("chat.views.LLMService.generate_stream")
    @patch("chat.views.LLMService.get_user_preferences")
    @patch("chat.views.HybridSearchService.search")
    def test_done_이벤트에_intent_정보_포함(
        self, mock_search, mock_pref, mock_llm
    ):
        """done 이벤트에 intent와 articles_count 정보가 포함되어야 한다"""
        from django.urls import reverse

        mock_search.return_value = []
        mock_pref.return_value = ""
        mock_llm.return_value = iter(["응답"])

        response = self.client.post(
            reverse("chat:chat-messages"),
            data={"message": "경제 뉴스 알려줘"},
            format="json",
        )

        payload = b"".join(response.streaming_content).decode("utf-8")

        self.assertIn('"intent":', payload)
        self.assertIn('"articles_count":', payload)
