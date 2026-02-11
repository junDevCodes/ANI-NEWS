"""
RAG 프롬프트 빌더 (RAGPromptBuilder) 테스트

기사 컨텍스트를 LLM 시스템 프롬프트에 주입하고
[1][2] 인용 형식을 지시하는 프롬프트를 검증한다.
"""

from django.test import TestCase
from django.utils import timezone

from chat.services.article_ranker import RankedArticle
from chat.services.hybrid_search import SearchResult
from chat.services.intent_classifier import ClassifiedIntent, IntentType
from chat.services.rag_prompt_builder import RAGPromptBuilder


# ============================================================
# 테스트 헬퍼
# ============================================================

def _make_ranked_article(
    rank=1, id="test-1", title="테스트 기사",
    summary="테스트 기사 요약",
    content="테스트 기사 본문 내용입니다. " * 20,
    url="https://news.example.com/1",
    category="economy",
    source="테스트뉴스",
    write_date=None,
    **kwargs,
) -> RankedArticle:
    """테스트용 RankedArticle 생성"""
    if write_date is None:
        write_date = timezone.now().strftime("%Y-%m-%d")
    article = SearchResult(
        id=id, title=title, summary=summary, content=content,
        url=url, category=category, source=source,
        write_date=write_date, keywords=kwargs.get("keywords", []),
    )
    return RankedArticle(
        article=article,
        rank=rank,
        final_score=kwargs.get("final_score", 0.8),
    )


def _make_intent(
    intent_type=IntentType.NEWS_SEARCH,
    keywords=None,
    category=None,
    time_range=None,
) -> ClassifiedIntent:
    """테스트용 ClassifiedIntent 생성"""
    return ClassifiedIntent(
        intent=intent_type,
        keywords=keywords or ["테스트"],
        category=category,
        time_range=time_range,
        confidence=0.9,
    )


# ============================================================
# 프롬프트 빌드 기본 테스트
# ============================================================

class PromptBuildBasicTest(TestCase):
    """기본 프롬프트 빌드 테스트"""

    def setUp(self):
        """테스트 초기화"""
        self.builder = RAGPromptBuilder()

    def test_기사_컨텍스트_포맷_포함(self):
        """프롬프트에 [1], [2] 형식의 기사 컨텍스트가 포함되어야 한다"""
        articles = [
            _make_ranked_article(rank=1, title="삼성전자 실적"),
            _make_ranked_article(rank=2, id="t2", title="SK하이닉스 전망"),
        ]
        intent = _make_intent()

        prompt = self.builder.build(articles, "삼성전자 실적 알려줘", intent)

        self.assertIn("[1]", prompt)
        self.assertIn("[2]", prompt)
        self.assertIn("삼성전자 실적", prompt)
        self.assertIn("SK하이닉스 전망", prompt)

    def test_인용_지시_포함(self):
        """프롬프트에 인용 형식 지시가 포함되어야 한다"""
        articles = [_make_ranked_article()]
        intent = _make_intent()

        prompt = self.builder.build(articles, "테스트", intent)

        # [1], [2] 형식으로 인용하라는 지시
        self.assertIn("[1]", prompt)
        self.assertTrue(
            "인용" in prompt or "출처" in prompt or "참고" in prompt,
            "인용 관련 지시가 포함되어야 함",
        )

    def test_URL_포함(self):
        """프롬프트에 기사 URL이 포함되어야 한다"""
        articles = [_make_ranked_article(url="https://news.example.com/special")]
        intent = _make_intent()

        prompt = self.builder.build(articles, "테스트", intent)

        self.assertIn("https://news.example.com/special", prompt)

    def test_출처_포함(self):
        """프롬프트에 기사 출처가 포함되어야 한다"""
        articles = [_make_ranked_article(source="한국경제")]
        intent = _make_intent()

        prompt = self.builder.build(articles, "테스트", intent)

        self.assertIn("한국경제", prompt)

    def test_빈_기사_목록_일반_프롬프트(self):
        """기사가 없으면 일반 대화 프롬프트를 반환해야 한다"""
        intent = _make_intent()

        prompt = self.builder.build([], "안녕하세요", intent)

        self.assertIsNotNone(prompt)
        self.assertNotIn("[1]", prompt)


# ============================================================
# 의도별 프롬프트 변형 테스트
# ============================================================

class IntentBasedPromptTest(TestCase):
    """의도 유형별 프롬프트 변형 테스트"""

    def setUp(self):
        """테스트 초기화"""
        self.builder = RAGPromptBuilder()
        self.articles = [_make_ranked_article()]

    def test_NEWS_SEARCH_의도_뉴스_분석_프롬프트(self):
        """NEWS_SEARCH 의도일 때 뉴스 분석 지시가 포함되어야 한다"""
        intent = _make_intent(IntentType.NEWS_SEARCH)
        prompt = self.builder.build(self.articles, "경제 뉴스", intent)

        self.assertTrue(
            "뉴스" in prompt or "기사" in prompt or "분석" in prompt,
            "뉴스 분석 관련 지시가 포함되어야 함",
        )

    def test_GENERAL_의도_기사_없이_일반_대화(self):
        """GENERAL 의도일 때는 기사 컨텍스트 없이 일반 대화 프롬프트"""
        intent = _make_intent(IntentType.GENERAL)
        prompt = self.builder.build([], "안녕하세요", intent)

        self.assertNotIn("[1]", prompt)

    def test_FOLLOW_UP_의도_후속_질문_프롬프트(self):
        """FOLLOW_UP 의도일 때 이전 맥락 참조 지시가 포함되어야 한다"""
        intent = _make_intent(IntentType.FOLLOW_UP)
        prompt = self.builder.build(self.articles, "더 자세히", intent)

        self.assertTrue(
            "이전" in prompt or "추가" in prompt or "보충" in prompt,
            "후속 질문 관련 지시가 포함되어야 함",
        )


# ============================================================
# 토큰 제한 테스트
# ============================================================

class TokenLimitTest(TestCase):
    """기사 컨텍스트 토큰 제한 테스트"""

    def setUp(self):
        """테스트 초기화"""
        self.builder = RAGPromptBuilder()

    def test_긴_기사_내용_절단(self):
        """기사 내용이 길면 절단되어야 한다"""
        long_content = "매우 긴 기사 본문 " * 500  # ~3000자
        articles = [_make_ranked_article(content=long_content)]
        intent = _make_intent()

        prompt = self.builder.build(articles, "테스트", intent)

        # 프롬프트 전체 길이가 합리적 범위 내
        self.assertLess(len(prompt), 15000)

    def test_다수_기사_컨텍스트_길이_제한(self):
        """기사 수가 많아도 전체 프롬프트가 토큰 제한 내여야 한다"""
        articles = [
            _make_ranked_article(
                rank=i + 1,
                id=f"t{i}",
                title=f"기사 {i}",
                content="테스트 본문 " * 100,
            )
            for i in range(10)
        ]
        intent = _make_intent()

        prompt = self.builder.build(articles, "테스트", intent)

        # 모든 기사가 포함되거나, 길이 제한으로 일부만 포함
        self.assertLess(len(prompt), 15000)

    def test_빈_요약_대체(self):
        """요약이 없으면 본문 앞부분으로 대체해야 한다"""
        articles = [_make_ranked_article(
            summary="",
            content="이것은 기사 본문의 첫 부분입니다. " * 10,
        )]
        intent = _make_intent()

        prompt = self.builder.build(articles, "테스트", intent)

        # 본문 앞부분이 컨텍스트에 포함
        self.assertIn("기사 본문의 첫 부분", prompt)


# ============================================================
# 사용자 컨텍스트 주입 테스트
# ============================================================

class UserContextTest(TestCase):
    """사용자 컨텍스트 주입 테스트"""

    def setUp(self):
        """테스트 초기화"""
        self.builder = RAGPromptBuilder()

    def test_사용자_선호_정보_포함(self):
        """사용자 선호 정보가 프롬프트에 포함되어야 한다"""
        articles = [_make_ranked_article()]
        intent = _make_intent()

        prompt = self.builder.build(
            articles, "테스트", intent,
            user_preferences="선호 카테고리=경제, 선호 키워드=삼성전자",
        )

        self.assertIn("삼성전자", prompt)

    def test_대화_요약_포함(self):
        """이전 대화 요약이 있으면 프롬프트에 포함되어야 한다"""
        articles = [_make_ranked_article()]
        intent = _make_intent()

        prompt = self.builder.build(
            articles, "테스트", intent,
            context_summary="사용자가 반도체 산업에 관심이 많다.",
        )

        self.assertIn("반도체 산업", prompt)
