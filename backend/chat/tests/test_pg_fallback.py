"""
PostgreSQL Fallback 검색 테스트

ES 검색 실패/결과 없음 시 PostgreSQL로 fallback하여
기사를 검색하는 로직을 검증한다.
"""

from datetime import timedelta
from unittest.mock import MagicMock, patch

from django.test import TestCase
from django.utils import timezone

from articles.factories import ArticleFactory, CategoryFactory, SourceFactory
from chat.services.hybrid_search import HybridSearchService, SearchResult


# ============================================================
# PG Fallback 기본 동작 테스트
# ============================================================

class PGFallbackBasicTest(TestCase):
    """PG Fallback 기본 동작 검증"""

    def setUp(self):
        self.service = HybridSearchService()
        self.category = CategoryFactory(code="economy", name="경제")
        self.source = SourceFactory(name="테스트뉴스")

    def test_ES_실패시_PG_fallback_동작(self):
        """ES 검색이 빈 결과를 반환하면 PG fallback이 실행되어야 한다"""
        ArticleFactory(
            title="삼성전자 실적 발표",
            content="삼성전자가 1분기 실적을 발표했다",
            category=self.category,
            source=self.source,
        )

        # ES 검색을 mock하여 빈 결과 반환
        with patch.object(self.service, "_search_text", return_value=[]):
            with patch.object(self.service, "_generate_query_embedding", return_value=None):
                results = self.service.search(
                    keywords=["삼성전자"],
                    pg_fallback=True,
                )

        self.assertTrue(len(results) > 0)
        self.assertEqual(results[0].title, "삼성전자 실적 발표")

    def test_PG_fallback_비활성화시_빈_결과(self):
        """pg_fallback=False이면 ES 결과 없을 때 빈 리스트를 반환해야 한다"""
        ArticleFactory(
            title="삼성전자 실적 발표",
            category=self.category,
            source=self.source,
        )

        with patch.object(self.service, "_search_text", return_value=[]):
            with patch.object(self.service, "_generate_query_embedding", return_value=None):
                results = self.service.search(
                    keywords=["삼성전자"],
                    pg_fallback=False,
                )

        self.assertEqual(results, [])

    def test_PG_결과가_SearchResult_데이터클래스(self):
        """PG fallback 결과가 SearchResult 데이터클래스로 변환되어야 한다"""
        ArticleFactory(
            title="테스트 기사",
            content="테스트 본문",
            category=self.category,
            source=self.source,
            url="https://example.com/1",
        )

        with patch.object(self.service, "_search_text", return_value=[]):
            with patch.object(self.service, "_generate_query_embedding", return_value=None):
                results = self.service.search(
                    keywords=["테스트"],
                    pg_fallback=True,
                )

        self.assertIsInstance(results[0], SearchResult)
        self.assertEqual(results[0].title, "테스트 기사")
        self.assertEqual(results[0].category, "economy")
        self.assertEqual(results[0].source, "테스트뉴스")
        self.assertEqual(results[0].url, "https://example.com/1")


# ============================================================
# PG Fallback 필터링 테스트
# ============================================================

class PGFallbackFilterTest(TestCase):
    """PG Fallback의 카테고리/시간/키워드 필터링 검증"""

    def setUp(self):
        self.service = HybridSearchService()
        self.cat_economy = CategoryFactory(code="economy", name="경제")
        self.cat_it = CategoryFactory(code="IT_science", name="IT과학")
        self.source = SourceFactory(name="테스트뉴스")

    def test_카테고리_필터(self):
        """카테고리 필터가 PG 쿼리에 정상 적용되어야 한다"""
        ArticleFactory(title="경제 기사", category=self.cat_economy, source=self.source)
        ArticleFactory(title="IT 기사", category=self.cat_it, source=self.source)

        with patch.object(self.service, "_search_text", return_value=[]):
            with patch.object(self.service, "_generate_query_embedding", return_value=None):
                results = self.service.search(
                    keywords=["기사"],
                    category="economy",
                    pg_fallback=True,
                )

        titles = [r.title for r in results]
        self.assertIn("경제 기사", titles)
        self.assertNotIn("IT 기사", titles)

    def test_시간_범위_필터(self):
        """시간 범위 필터가 PG 쿼리에 정상 적용되어야 한다"""
        # 오늘 기사
        ArticleFactory(
            title="오늘 기사",
            write_date=timezone.now(),
            category=self.cat_economy,
            source=self.source,
        )
        # 한 달 전 기사
        ArticleFactory(
            title="오래된 기사",
            write_date=timezone.now() - timedelta(days=40),
            category=self.cat_economy,
            source=self.source,
        )

        with patch.object(self.service, "_search_text", return_value=[]):
            with patch.object(self.service, "_generate_query_embedding", return_value=None):
                results = self.service.search(
                    keywords=["기사"],
                    time_range="week",
                    pg_fallback=True,
                )

        titles = [r.title for r in results]
        self.assertIn("오늘 기사", titles)
        self.assertNotIn("오래된 기사", titles)

    def test_키워드_빈_리스트_카테고리_있으면_검색_실행(self):
        """키워드가 비어있어도 카테고리 필터가 있으면 검색이 실행되어야 한다"""
        ArticleFactory(
            title="경제 최신 기사",
            category=self.cat_economy,
            source=self.source,
        )

        with patch.object(self.service, "_search_text", return_value=[]):
            with patch.object(self.service, "_generate_query_embedding", return_value=None):
                results = self.service.search(
                    keywords=[],
                    category="economy",
                    pg_fallback=True,
                )

        self.assertTrue(len(results) > 0)

    def test_키워드_카테고리_시간_모두_없으면_빈_결과(self):
        """키워드, 카테고리, 시간 모두 없으면 빈 리스트를 반환해야 한다"""
        ArticleFactory(category=self.cat_economy, source=self.source)

        results = self.service.search(
            keywords=[],
            category=None,
            time_range=None,
            pg_fallback=True,
        )

        self.assertEqual(results, [])

    def test_소프트_삭제된_기사_제외(self):
        """deleted_at이 설정된 기사는 PG fallback에서 제외되어야 한다"""
        ArticleFactory(
            title="정상 기사",
            category=self.cat_economy,
            source=self.source,
        )
        ArticleFactory(
            title="삭제된 기사",
            category=self.cat_economy,
            source=self.source,
            deleted_at=timezone.now(),
        )

        with patch.object(self.service, "_search_text", return_value=[]):
            with patch.object(self.service, "_generate_query_embedding", return_value=None):
                results = self.service.search(
                    keywords=["기사"],
                    pg_fallback=True,
                )

        titles = [r.title for r in results]
        self.assertIn("정상 기사", titles)
        self.assertNotIn("삭제된 기사", titles)

    def test_최신순_정렬(self):
        """PG fallback 결과가 최신순으로 정렬되어야 한다"""
        old_article = ArticleFactory(
            title="오래된 기사",
            write_date=timezone.now() - timedelta(days=5),
            category=self.cat_economy,
            source=self.source,
        )
        new_article = ArticleFactory(
            title="최신 기사",
            write_date=timezone.now(),
            category=self.cat_economy,
            source=self.source,
        )

        with patch.object(self.service, "_search_text", return_value=[]):
            with patch.object(self.service, "_generate_query_embedding", return_value=None):
                results = self.service.search(
                    keywords=["기사"],
                    pg_fallback=True,
                )

        self.assertEqual(results[0].title, "최신 기사")

    def test_limit_제한(self):
        """PG fallback이 limit 개수를 초과하면 안 된다"""
        for i in range(10):
            ArticleFactory(
                title=f"기사 {i}",
                category=self.cat_economy,
                source=self.source,
            )

        with patch.object(self.service, "_search_text", return_value=[]):
            with patch.object(self.service, "_generate_query_embedding", return_value=None):
                results = self.service.search(
                    keywords=["기사"],
                    limit=3,
                    pg_fallback=True,
                )

        self.assertLessEqual(len(results), 3)


# ============================================================
# 키워드 OR 검색 테스트
# ============================================================

class PGFallbackKeywordORSearchTest(TestCase):
    """PG Fallback의 키워드 OR 검색 로직 검증"""

    def setUp(self):
        self.service = HybridSearchService()
        self.category = CategoryFactory(code="economy", name="경제")
        self.source = SourceFactory(name="테스트뉴스")

    def test_복수_키워드_OR_검색(self):
        """복수 키워드가 OR로 결합되어 각각 매칭되어야 한다"""
        ArticleFactory(
            title="삼성전자 실적 발표",
            content="삼성전자가 실적을 발표했다",
            category=self.category,
            source=self.source,
        )
        ArticleFactory(
            title="SK하이닉스 전망",
            content="SK하이닉스 반도체 전망이 밝다",
            category=self.category,
            source=self.source,
        )
        ArticleFactory(
            title="날씨 예보",
            content="오늘 날씨가 맑겠습니다",
            category=self.category,
            source=self.source,
        )

        with patch.object(self.service, "_search_text", return_value=[]):
            with patch.object(self.service, "_generate_query_embedding", return_value=None):
                results = self.service.search(
                    keywords=["삼성전자", "SK하이닉스"],
                    pg_fallback=True,
                )

        titles = [r.title for r in results]
        self.assertIn("삼성전자 실적 발표", titles)
        self.assertIn("SK하이닉스 전망", titles)
        self.assertNotIn("날씨 예보", titles)

    def test_title_content_양쪽_검색(self):
        """키워드가 제목이나 본문 어디에든 있으면 매칭되어야 한다"""
        # 제목에만 키워드 있는 기사
        ArticleFactory(
            title="반도체 뉴스",
            content="본문에는 해당 내용 없음",
            category=self.category,
            source=self.source,
        )
        # 본문에만 키워드 있는 기사
        ArticleFactory(
            title="경제 전망",
            content="반도체 시장이 성장하고 있다",
            category=self.category,
            source=self.source,
        )

        with patch.object(self.service, "_search_text", return_value=[]):
            with patch.object(self.service, "_generate_query_embedding", return_value=None):
                results = self.service.search(
                    keywords=["반도체"],
                    pg_fallback=True,
                )

        self.assertEqual(len(results), 2)


# ============================================================
# 검색 흐름 통합 테스트 (ES → PG fallback)
# ============================================================

class SearchFlowIntegrationTest(TestCase):
    """ES 검색 → PG fallback 전체 흐름 통합 검증"""

    def setUp(self):
        self.service = HybridSearchService()
        self.category = CategoryFactory(code="economy", name="경제")
        self.source = SourceFactory(name="테스트뉴스")

    def test_ES_결과_있으면_PG_fallback_호출안함(self):
        """ES 검색 결과가 있으면 PG fallback을 호출하지 않아야 한다"""
        es_hit = {
            "_id": "es-1",
            "_score": 5.0,
            "_source": {
                "title": "ES에서 찾은 기사",
                "summary": "요약",
                "content": "본문",
                "url": "https://example.com/1",
                "category_name": "economy",
                "source_name": "테스트",
                "write_date": "2026-02-12",
            },
        }

        with patch.object(self.service, "_search_text", return_value=[es_hit]):
            with patch.object(self.service, "_generate_query_embedding", return_value=None):
                with patch.object(self.service, "_search_postgresql") as mock_pg:
                    results = self.service.search(
                        keywords=["기사"],
                        pg_fallback=True,
                    )

        mock_pg.assert_not_called()
        self.assertEqual(results[0].title, "ES에서 찾은 기사")

    def test_키워드_없고_시간필터만_있을때_PG_검색(self):
        """키워드 없이 시간 필터만 있으면 PG에서 최신 기사를 반환해야 한다"""
        ArticleFactory(
            title="오늘 경제 뉴스",
            write_date=timezone.now(),
            category=self.category,
            source=self.source,
        )

        # 키워드 없이 시간 필터만 전달
        with patch.object(self.service, "_generate_query_embedding", return_value=None):
            results = self.service.search(
                keywords=[],
                time_range="today",
                pg_fallback=True,
            )

        self.assertTrue(len(results) > 0)
