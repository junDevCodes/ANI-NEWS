"""
RAG Grounding 강화 테스트 (Perplexity 방식)

검색 결과 유무에 따른 시스템 프롬프트 변형과
Forced Grounding(강제 인용) 규칙을 검증한다.
"""

from django.test import TestCase

from chat.services.article_ranker import RankedArticle
from chat.services.hybrid_search import SearchResult
from chat.services.intent_classifier import ClassifiedIntent, IntentType
from chat.services.rag_prompt_builder import RAGPromptBuilder


# ============================================================
# 테스트 헬퍼
# ============================================================

def _make_search_result(**kwargs):
    """테스트용 SearchResult 생성"""
    defaults = {
        "id": "test-1",
        "title": "테스트 기사 제목",
        "summary": "테스트 기사 요약",
        "content": "테스트 기사 본문입니다. " * 10,
        "url": "https://news.example.com/1",
        "category": "economy",
        "source": "테스트뉴스",
        "write_date": "2026-02-12",
    }
    defaults.update(kwargs)
    return SearchResult(**defaults)


def _make_ranked_article(rank=1, **kwargs):
    """테스트용 RankedArticle 생성"""
    article = _make_search_result(**kwargs)
    return RankedArticle(article=article, rank=rank, final_score=0.8)


def _make_intent(intent_type=IntentType.NEWS_SEARCH, **kwargs):
    """테스트용 ClassifiedIntent 생성"""
    defaults = {
        "intent": intent_type,
        "keywords": ["삼성전자"],
        "category": None,
        "time_range": None,
        "confidence": 0.9,
    }
    defaults.update(kwargs)
    return ClassifiedIntent(**defaults)


# ============================================================
# Forced Grounding 프롬프트 테스트 — 기사 있을 때
# ============================================================

class ForcedGroundingWithArticlesTest(TestCase):
    """검색 결과가 있을 때 Forced Grounding 프롬프트 검증"""

    def setUp(self):
        self.builder = RAGPromptBuilder()
        self.articles = [
            _make_ranked_article(rank=1, title="삼성전자 1분기 실적 발표"),
            _make_ranked_article(rank=2, id="t2", title="반도체 수출 호조"),
        ]
        self.intent = _make_intent(IntentType.NEWS_SEARCH)

    def test_NEWS_SEARCH_제공된_기사만_사용_지시(self):
        """NEWS_SEARCH 의도에서 '제공된 참고 기사의 정보만 사용' 지시가 포함되어야 한다"""
        prompt = self.builder.build(self.articles, "삼성전자 뉴스", self.intent)

        self.assertIn("제공된 참고 기사", prompt)

    def test_NEWS_SEARCH_인라인_인용_형식_지시(self):
        """[1], [2] 형식의 인라인 인용 규칙이 포함되어야 한다"""
        prompt = self.builder.build(self.articles, "삼성전자 뉴스", self.intent)

        self.assertIn("[1]", prompt)
        self.assertIn("[2]", prompt)
        # 인용 규칙 섹션 존재
        self.assertIn("인용 규칙", prompt)

    def test_NEWS_SEARCH_참고_기사_섹션_나열_지시(self):
        """'참고 기사' 섹션 나열 지시가 포함되어야 한다"""
        prompt = self.builder.build(self.articles, "삼성전자 뉴스", self.intent)

        self.assertIn("참고 기사", prompt)

    def test_NEWS_SEARCH_외부_지식_추가_금지(self):
        """'외부 지식을 추가하지 마라' 지시가 포함되어야 한다"""
        prompt = self.builder.build(self.articles, "삼성전자 뉴스", self.intent)

        self.assertIn("외부 지식을 추가하지 마라", prompt)

    def test_FOLLOW_UP_인용_지시_포함(self):
        """FOLLOW_UP 의도에서도 인용 지시가 포함되어야 한다"""
        intent = _make_intent(IntentType.FOLLOW_UP)
        prompt = self.builder.build(self.articles, "더 자세히", intent)

        self.assertIn("[1]", prompt)
        # 출처 인용 관련 지시 확인
        self.assertTrue(
            "인용" in prompt or "출처" in prompt,
            "FOLLOW_UP에서도 인용/출처 지시가 포함되어야 함",
        )


# ============================================================
# No-Results 프롬프트 테스트 — 기사 없을 때
# ============================================================

class NoResultsPromptTest(TestCase):
    """검색 결과가 없을 때 프롬프트 검증 (Perplexity 방식)"""

    def setUp(self):
        self.builder = RAGPromptBuilder()

    def test_NEWS_SEARCH_기사_없으면_검색결과_없음_안내(self):
        """NEWS_SEARCH 의도에서 기사가 없으면 '찾지 못했습니다' 안내가 포함되어야 한다"""
        intent = _make_intent(IntentType.NEWS_SEARCH)
        prompt = self.builder.build([], "삼성전자 뉴스 알려줘", intent)

        self.assertIn("찾지 못했", prompt)

    def test_NEWS_SEARCH_기사_없을_때_검색어_제안_지시(self):
        """검색 결과 없을 때 다른 검색어를 제안하라는 지시가 포함되어야 한다"""
        intent = _make_intent(IntentType.NEWS_SEARCH)
        prompt = self.builder.build([], "삼성전자 뉴스", intent)

        self.assertIn("검색어", prompt)

    def test_NEWS_SEARCH_기사_없을_때_링크불가_표현_금지(self):
        """'링크를 제공할 수 없다' 표현 금지 규칙이 포함되어야 한다"""
        intent = _make_intent(IntentType.NEWS_SEARCH)
        prompt = self.builder.build([], "삼성전자 뉴스", intent)

        self.assertIn("링크를 제공할 수 없다", prompt)
        # 이 문구가 '사용하지 마라' 맥락에서 포함됨
        self.assertIn("사용하지 마라", prompt)

    def test_NEWS_SEARCH_기사_없을_때_실시간검색_표현_금지(self):
        """'실시간 검색 기능이 없다' 표현 금지 규칙이 포함되어야 한다"""
        intent = _make_intent(IntentType.NEWS_SEARCH)
        prompt = self.builder.build([], "삼성전자 뉴스", intent)

        self.assertIn("실시간 검색 기능이 없다", prompt)

    def test_일반지식으로_답하되_문구_불포함(self):
        """'일반적인 지식으로 답하되' 문구가 NEWS_SEARCH 프롬프트에 포함되면 안 된다"""
        intent = _make_intent(IntentType.NEWS_SEARCH)
        prompt = self.builder.build([], "삼성전자 뉴스", intent)

        self.assertNotIn("일반적인 지식으로 답하되", prompt)

    def test_GENERAL_의도_기사_없을_때_친절한_답변_프롬프트(self):
        """GENERAL 의도에서 기사 없으면 자유로운 대화가 가능해야 한다"""
        intent = _make_intent(IntentType.GENERAL)
        prompt = self.builder.build([], "안녕하세요", intent)

        self.assertIn("친절", prompt)
        # GENERAL에서는 '찾지 못했' 없어야 함
        self.assertNotIn("찾지 못했", prompt)

    def test_FOLLOW_UP_의도_기사_없을_때_이전맥락_참고(self):
        """FOLLOW_UP 의도에서 기사 없으면 이전 대화 기반 답변 지시가 있어야 한다"""
        intent = _make_intent(IntentType.FOLLOW_UP)
        prompt = self.builder.build([], "그래서?", intent)

        self.assertIn("이전 대화", prompt)
        # 새로운 정보 추가 금지 지시 확인
        self.assertIn("새로운 정보를 추가하지", prompt)

    def test_대화_요약_주입(self):
        """기사 없어도 대화 요약이 프롬프트에 포함되어야 한다"""
        intent = _make_intent(IntentType.NEWS_SEARCH)
        prompt = self.builder.build(
            [], "삼성전자 뉴스",
            intent,
            context_summary="사용자가 반도체 관련 뉴스에 관심",
        )

        self.assertIn("반도체 관련 뉴스에 관심", prompt)


# ============================================================
# 하위 호환성 테스트
# ============================================================

class BackwardCompatibilityTest(TestCase):
    """기존 _build_general_prompt 호출 하위 호환성"""

    def test_build_general_prompt_별칭_동작(self):
        """_build_general_prompt가 _build_no_results_prompt의 별칭으로 동작해야 한다"""
        builder = RAGPromptBuilder()
        intent = _make_intent(IntentType.NEWS_SEARCH)

        prompt_new = builder._build_no_results_prompt(intent, "", "")
        prompt_old = builder._build_general_prompt(intent, "", "")

        self.assertEqual(prompt_new, prompt_old)


# ============================================================
# URL 인용 규칙 테스트
# ============================================================

class URLCitationRulesTest(TestCase):
    """URL 인용 규칙 강화 검증"""

    def setUp(self):
        self.builder = RAGPromptBuilder()

    def test_참고기사_URL_나열_금지_지시_포함(self):
        """인용 규칙에 참고 기사 URL 나열 금지 지시가 포함되어야 한다"""
        articles = [
            _make_ranked_article(rank=1, id="42", title="테스트 기사"),
        ]
        intent = _make_intent(IntentType.NEWS_SEARCH)
        prompt = self.builder.build(articles, "테스트", intent)

        self.assertIn("참고 기사 목록이나 URL을 절대 나열하지 마라", prompt)

    def test_내부_링크_형식_제공(self):
        """기사 컨텍스트에 /news/{id} 형식의 내부 링크가 포함되어야 한다"""
        articles = [
            _make_ranked_article(rank=1, id="42", title="테스트 기사"),
        ]
        intent = _make_intent(IntentType.NEWS_SEARCH)
        prompt = self.builder.build(articles, "테스트", intent)

        self.assertIn("/news/42", prompt)
