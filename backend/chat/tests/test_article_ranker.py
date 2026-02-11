"""
기사 랭킹 서비스 (ArticleRanker) 테스트

다요인 랭킹 알고리즘을 검증한다:
- 관련성 (40%): RRF 스코어 정규화
- 최신성 (30%): 작성일 시간 감쇠
- 다양성 (15%): 카테고리/출처 중복 패널티
- 사용자 선호 (15%): 선호 카테고리/키워드 부스트
"""

from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch

from django.test import TestCase
from django.utils import timezone

from chat.services.article_ranker import ArticleRanker, RankedArticle
from chat.services.hybrid_search import SearchResult


# ============================================================
# 테스트 헬퍼
# ============================================================

def _make_search_result(
    id="test-1",
    title="테스트 기사",
    category="economy",
    source="테스트뉴스",
    write_date=None,
    rrf_score=0.03,
    keywords=None,
    **kwargs,
) -> SearchResult:
    """테스트용 SearchResult 생성 헬퍼"""
    if write_date is None:
        write_date = timezone.now().strftime("%Y-%m-%d")
    return SearchResult(
        id=id,
        title=title,
        summary=kwargs.get("summary", f"{title} 요약"),
        content=kwargs.get("content", f"{title} 본문"),
        url=kwargs.get("url", f"https://news.example.com/{id}"),
        category=category,
        source=source,
        write_date=write_date,
        keywords=keywords or [],
        rrf_score=rrf_score,
        text_score=kwargs.get("text_score", 0.0),
        vector_score=kwargs.get("vector_score", 0.0),
    )


# ============================================================
# 관련성 스코어 테스트 (40%)
# ============================================================

class RelevanceScoreTest(TestCase):
    """관련성 스코어 (RRF 기반) 테스트"""

    def setUp(self):
        """테스트 초기화"""
        self.ranker = ArticleRanker()

    def test_RRF_스코어_정규화_0_1_범위(self):
        """관련성 스코어가 0~1 범위로 정규화되어야 한다"""
        results = [
            _make_search_result(id="a", rrf_score=0.05),
            _make_search_result(id="b", rrf_score=0.03),
            _make_search_result(id="c", rrf_score=0.01),
        ]

        scores = self.ranker._calculate_relevance_scores(results)

        for score in scores.values():
            self.assertGreaterEqual(score, 0.0)
            self.assertLessEqual(score, 1.0)

    def test_최고_RRF_스코어_관련성_1점(self):
        """가장 높은 RRF 스코어의 관련성은 1.0이어야 한다"""
        results = [
            _make_search_result(id="a", rrf_score=0.05),
            _make_search_result(id="b", rrf_score=0.01),
        ]

        scores = self.ranker._calculate_relevance_scores(results)

        self.assertEqual(scores["a"], 1.0)

    def test_단일_결과_관련성_1점(self):
        """결과가 하나일 때 관련성은 1.0이어야 한다"""
        results = [_make_search_result(id="a", rrf_score=0.03)]

        scores = self.ranker._calculate_relevance_scores(results)

        self.assertEqual(scores["a"], 1.0)


# ============================================================
# 최신성 스코어 테스트 (30%)
# ============================================================

class RecencyScoreTest(TestCase):
    """최신성 스코어 (시간 감쇠) 테스트"""

    def setUp(self):
        """테스트 초기화"""
        self.ranker = ArticleRanker()

    def test_오늘_기사_높은_최신성(self):
        """오늘 작성된 기사는 높은 최신성 스코어를 가져야 한다"""
        # 현재 시각으로 설정하여 시간 차이 최소화
        now_str = timezone.now().strftime("%Y-%m-%d %H:%M:%S")
        results = [_make_search_result(id="a", write_date=now_str)]

        scores = self.ranker._calculate_recency_scores(results)

        self.assertGreaterEqual(scores["a"], 0.9)

    def test_오래된_기사_낮은_최신성(self):
        """30일 이전 기사는 낮은 최신성 스코어를 가져야 한다"""
        old_date = (timezone.now() - timedelta(days=30)).strftime("%Y-%m-%d")
        results = [_make_search_result(id="a", write_date=old_date)]

        scores = self.ranker._calculate_recency_scores(results)

        self.assertLessEqual(scores["a"], 0.5)

    def test_최신순_스코어_내림차순(self):
        """최신 기사가 더 높은 최신성 스코어를 가져야 한다"""
        now = timezone.now()
        results = [
            _make_search_result(
                id="recent",
                write_date=(now - timedelta(days=1)).strftime("%Y-%m-%d"),
            ),
            _make_search_result(
                id="old",
                write_date=(now - timedelta(days=14)).strftime("%Y-%m-%d"),
            ),
        ]

        scores = self.ranker._calculate_recency_scores(results)

        self.assertGreater(scores["recent"], scores["old"])

    def test_잘못된_날짜_형식_기본값(self):
        """잘못된 날짜 형식은 기본 최신성 0.5를 반환해야 한다"""
        results = [_make_search_result(id="a", write_date="invalid-date")]

        scores = self.ranker._calculate_recency_scores(results)

        self.assertEqual(scores["a"], 0.5)


# ============================================================
# 다양성 스코어 테스트 (15%)
# ============================================================

class DiversityScoreTest(TestCase):
    """다양성 스코어 (카테고리/출처 중복 패널티) 테스트"""

    def setUp(self):
        """테스트 초기화"""
        self.ranker = ArticleRanker()

    def test_카테고리_다양성_첫_등장_높은_스코어(self):
        """카테고리가 처음 등장하면 높은 다양성 스코어를 가져야 한다"""
        results = [
            _make_search_result(id="a", category="economy"),
            _make_search_result(id="b", category="IT_science"),
            _make_search_result(id="c", category="sports"),
        ]

        scores = self.ranker._calculate_diversity_scores(results)

        # 모든 카테고리가 다르므로 모두 높은 다양성
        for score in scores.values():
            self.assertGreaterEqual(score, 0.7)

    def test_동일_카테고리_반복_시_감쇠(self):
        """같은 카테고리가 반복되면 다양성 스코어가 감소해야 한다"""
        results = [
            _make_search_result(id="a", category="economy", source="뉴스A"),
            _make_search_result(id="b", category="economy", source="뉴스B"),
            _make_search_result(id="c", category="economy", source="뉴스C"),
        ]

        scores = self.ranker._calculate_diversity_scores(results)

        # 첫 번째가 가장 높고, 이후 감소
        self.assertGreater(scores["a"], scores["b"])
        self.assertGreater(scores["b"], scores["c"])

    def test_동일_출처_반복_시_추가_감쇠(self):
        """같은 출처가 반복되면 추가 감쇠가 적용되어야 한다"""
        results = [
            _make_search_result(id="a", category="economy", source="같은출처"),
            _make_search_result(id="b", category="economy", source="같은출처"),
        ]

        scores = self.ranker._calculate_diversity_scores(results)

        # 같은 카테고리 + 같은 출처 → 더 큰 감쇠 (첫 등장 1.0 대비)
        self.assertLess(scores["b"], scores["a"])
        self.assertLess(scores["b"], 0.8)


# ============================================================
# 사용자 선호 스코어 테스트 (15%)
# ============================================================

class PreferenceScoreTest(TestCase):
    """사용자 선호 스코어 테스트"""

    def setUp(self):
        """테스트 초기화"""
        self.ranker = ArticleRanker()

    def test_선호_카테고리_부스트(self):
        """사용자 선호 카테고리에 해당하면 부스트되어야 한다"""
        results = [
            _make_search_result(id="a", category="economy"),
            _make_search_result(id="b", category="sports"),
        ]
        user_preferences = {"categories": ["economy"], "keywords": []}

        scores = self.ranker._calculate_preference_scores(results, user_preferences)

        self.assertGreater(scores["a"], scores["b"])

    def test_선호_키워드_부스트(self):
        """사용자 선호 키워드가 포함되면 부스트되어야 한다"""
        results = [
            _make_search_result(id="a", keywords=["삼성전자", "반도체"]),
            _make_search_result(id="b", keywords=["날씨", "기온"]),
        ]
        user_preferences = {"categories": [], "keywords": ["삼성전자"]}

        scores = self.ranker._calculate_preference_scores(results, user_preferences)

        self.assertGreater(scores["a"], scores["b"])

    def test_선호_정보_없으면_기본_스코어(self):
        """선호 정보가 없으면 모든 기사가 동일한 기본 스코어를 가져야 한다"""
        results = [
            _make_search_result(id="a"),
            _make_search_result(id="b"),
        ]

        scores = self.ranker._calculate_preference_scores(results, None)

        self.assertEqual(scores["a"], scores["b"])


# ============================================================
# 최종 랭킹 통합 테스트
# ============================================================

class FinalRankingTest(TestCase):
    """최종 가중 합산 랭킹 테스트"""

    def setUp(self):
        """테스트 초기화"""
        self.ranker = ArticleRanker()

    def test_가중_합산_스코어_정확성(self):
        """최종 스코어가 가중 합산 공식대로 계산되어야 한다"""
        results = [
            _make_search_result(
                id="a",
                rrf_score=0.05,
                write_date=timezone.now().strftime("%Y-%m-%d"),
                category="economy",
            ),
        ]

        ranked = self.ranker.rank(results, top_n=1)

        self.assertEqual(len(ranked), 1)
        # final_score = relevance*0.4 + recency*0.3 + diversity*0.15 + preference*0.15
        self.assertGreater(ranked[0].final_score, 0.0)
        self.assertLessEqual(ranked[0].final_score, 1.0)

    def test_상위_N개_결과_반환(self):
        """top_n 개수만큼만 결과를 반환해야 한다"""
        results = [
            _make_search_result(id=f"art-{i}", rrf_score=0.05 - i * 0.005)
            for i in range(10)
        ]

        ranked = self.ranker.rank(results, top_n=3)

        self.assertEqual(len(ranked), 3)

    def test_빈_결과_빈_리스트(self):
        """빈 결과는 빈 리스트를 반환해야 한다"""
        ranked = self.ranker.rank([], top_n=5)
        self.assertEqual(ranked, [])

    def test_결과_스코어_내림차순_정렬(self):
        """결과가 최종 스코어 내림차순으로 정렬되어야 한다"""
        results = [
            _make_search_result(id=f"art-{i}", rrf_score=0.01 + i * 0.01)
            for i in range(5)
        ]

        ranked = self.ranker.rank(results, top_n=5)

        for i in range(len(ranked) - 1):
            self.assertGreaterEqual(
                ranked[i].final_score, ranked[i + 1].final_score,
                "결과가 final_score 내림차순이어야 함",
            )

    def test_RankedArticle_원본_검색_결과_보존(self):
        """RankedArticle이 원본 SearchResult를 보존해야 한다"""
        original = _make_search_result(
            id="orig",
            title="원본 기사",
            url="https://example.com/orig",
        )

        ranked = self.ranker.rank([original], top_n=1)

        self.assertEqual(ranked[0].article.id, "orig")
        self.assertEqual(ranked[0].article.title, "원본 기사")
        self.assertEqual(ranked[0].article.url, "https://example.com/orig")

    def test_가중치_합계_1점(self):
        """가중치의 합이 1.0이어야 한다"""
        total = (
            self.ranker.WEIGHT_RELEVANCE
            + self.ranker.WEIGHT_RECENCY
            + self.ranker.WEIGHT_DIVERSITY
            + self.ranker.WEIGHT_PREFERENCE
        )
        self.assertAlmostEqual(total, 1.0, places=5)
