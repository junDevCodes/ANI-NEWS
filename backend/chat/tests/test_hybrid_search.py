"""
하이브리드 검색 서비스 (HybridSearchService) 테스트

ES 텍스트 검색 + kNN 벡터 검색 → RRF 스코어 퓨전을 검증한다.
"""

from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch

from django.test import TestCase, override_settings
from django.utils import timezone

from chat.services.hybrid_search import (
    HybridSearchService,
    SearchResult,
)


# ============================================================
# 테스트 헬퍼: ES 검색 결과 mock 생성
# ============================================================

def _make_es_hit(doc_id, title, score, url=None, **kwargs):
    """ES 검색 결과 hit 하나를 생성하는 헬퍼"""
    source = {
        "title": title,
        "summary": kwargs.get("summary", f"{title} 요약"),
        "content": kwargs.get("content", f"{title} 본문 내용"),
        "url": url or f"https://news.example.com/{doc_id}",
        "category_name": kwargs.get("category_name", "economy"),
        "source_name": kwargs.get("source_name", "테스트뉴스"),
        "write_date": kwargs.get("write_date", "2026-02-11"),
        "keywords": kwargs.get("keywords", ["테스트"]),
        "image_url": kwargs.get("image_url", ""),
        "view_count": kwargs.get("view_count", 0),
        "like_count": kwargs.get("like_count", 0),
    }
    return {
        "_id": doc_id,
        "_score": score,
        "_source": source,
        "highlight": kwargs.get("highlight", {}),
    }


def _make_es_response(hits, total=None):
    """ES 검색 응답 전체를 생성하는 헬퍼"""
    if total is None:
        total = len(hits)
    return {
        "hits": {
            "total": {"value": total, "relation": "eq"},
            "hits": hits,
        }
    }


def _make_knn_response(hits, total=None):
    """ES kNN 검색 응답을 생성하는 헬퍼"""
    return _make_es_response(hits, total)


# ============================================================
# RRF 알고리즘 단위 테스트
# ============================================================

class RRFAlgorithmTest(TestCase):
    """Reciprocal Rank Fusion (RRF) 스코어 퓨전 단위 테스트"""

    def setUp(self):
        """테스트 초기화"""
        self.service = HybridSearchService()

    def test_RRF_스코어_정확_계산(self):
        """RRF 스코어가 1/(k+rank) 공식대로 정확히 계산되어야 한다"""
        # 텍스트 검색: doc_a(1위), doc_b(2위)
        text_results = [
            _make_es_hit("a", "기사 A", 10.0),
            _make_es_hit("b", "기사 B", 8.0),
        ]
        # kNN 검색: doc_b(1위), doc_c(2위)
        knn_results = [
            _make_es_hit("b", "기사 B", 0.95),
            _make_es_hit("c", "기사 C", 0.85),
        ]

        results = self.service._fuse_scores_rrf(text_results, knn_results)

        # doc_b는 양쪽 모두 있으므로 가장 높은 RRF 스코어
        scores = {r.id: r.rrf_score for r in results}
        # doc_b: 1/(60+2) + 1/(60+1) = 1/62 + 1/61 ≈ 0.03252
        # doc_a: 1/(60+1) + 0 = 1/61 ≈ 0.01639
        # doc_c: 0 + 1/(60+2) = 1/62 ≈ 0.01613
        self.assertGreater(scores["b"], scores["a"])
        self.assertGreater(scores["a"], scores["c"])

    def test_RRF_중복_문서_통합(self):
        """동일 URL 문서가 양쪽에 있으면 스코어가 합산되어야 한다"""
        url = "https://news.example.com/shared"
        text_results = [_make_es_hit("x", "공유 기사", 10.0, url=url)]
        knn_results = [_make_es_hit("x", "공유 기사", 0.9, url=url)]

        results = self.service._fuse_scores_rrf(text_results, knn_results)

        # 결과는 1개여야 하고, 양쪽 스코어가 합산되어야 함
        self.assertEqual(len(results), 1)
        expected_rrf = 1 / (60 + 1) + 1 / (60 + 1)
        self.assertAlmostEqual(results[0].rrf_score, expected_rrf, places=5)

    def test_RRF_텍스트만_결과_있을_때(self):
        """텍스트 검색 결과만 있을 때도 정상 동작해야 한다"""
        text_results = [
            _make_es_hit("a", "기사 A", 10.0),
            _make_es_hit("b", "기사 B", 8.0),
        ]
        knn_results = []

        results = self.service._fuse_scores_rrf(text_results, knn_results)

        self.assertEqual(len(results), 2)
        # 텍스트 스코어만 RRF에 반영
        for r in results:
            self.assertGreater(r.rrf_score, 0)
            self.assertGreater(r.text_score, 0)
            self.assertEqual(r.vector_score, 0.0)

    def test_RRF_벡터만_결과_있을_때(self):
        """kNN 결과만 있을 때도 정상 동작해야 한다"""
        text_results = []
        knn_results = [
            _make_es_hit("a", "기사 A", 0.95),
            _make_es_hit("b", "기사 B", 0.85),
        ]

        results = self.service._fuse_scores_rrf(text_results, knn_results)

        self.assertEqual(len(results), 2)
        for r in results:
            self.assertGreater(r.rrf_score, 0)
            self.assertEqual(r.text_score, 0.0)
            self.assertGreater(r.vector_score, 0)

    def test_RRF_양쪽_빈_결과(self):
        """양쪽 결과가 비어 있으면 빈 리스트를 반환해야 한다"""
        results = self.service._fuse_scores_rrf([], [])
        self.assertEqual(results, [])

    def test_RRF_결과_정렬_내림차순(self):
        """결과가 RRF 스코어 내림차순으로 정렬되어야 한다"""
        text_results = [
            _make_es_hit("a", "기사 A", 10.0),
            _make_es_hit("b", "기사 B", 8.0),
            _make_es_hit("c", "기사 C", 6.0),
        ]
        knn_results = [
            _make_es_hit("c", "기사 C", 0.95),
            _make_es_hit("b", "기사 B", 0.85),
        ]

        results = self.service._fuse_scores_rrf(text_results, knn_results)

        for i in range(len(results) - 1):
            self.assertGreaterEqual(
                results[i].rrf_score, results[i + 1].rrf_score,
                f"결과가 RRF 스코어 내림차순으로 정렬되어야 함",
            )


# ============================================================
# 필터 구성 테스트
# ============================================================

class FilterBuildTest(TestCase):
    """ES 검색 필터 구성 테스트"""

    def setUp(self):
        """테스트 초기화"""
        self.service = HybridSearchService()

    def test_카테고리_필터_구성(self):
        """카테고리가 주어지면 term 필터가 포함되어야 한다"""
        filters = self.service._build_filters(category="economy", time_range=None)
        # category_code term 필터 존재 확인
        has_category = any(
            "term" in f and f["term"].get("category_code") == "economy"
            for f in filters
        )
        self.assertTrue(has_category, "카테고리 term 필터가 있어야 함")

    def test_시간_범위_today_필터(self):
        """time_range='today'이면 오늘 날짜 range 필터가 포함되어야 한다"""
        filters = self.service._build_filters(category=None, time_range="today")
        has_range = any("range" in f for f in filters)
        self.assertTrue(has_range, "today range 필터가 있어야 함")

    def test_시간_범위_week_필터(self):
        """time_range='week'이면 7일 전부터의 range 필터가 포함되어야 한다"""
        filters = self.service._build_filters(category=None, time_range="week")
        has_range = any("range" in f for f in filters)
        self.assertTrue(has_range, "week range 필터가 있어야 함")

    def test_시간_범위_month_필터(self):
        """time_range='month'이면 30일 전부터의 range 필터가 포함되어야 한다"""
        filters = self.service._build_filters(category=None, time_range="month")
        has_range = any("range" in f for f in filters)
        self.assertTrue(has_range, "month range 필터가 있어야 함")

    def test_필터_없음(self):
        """카테고리와 시간 범위가 없으면 빈 필터 리스트를 반환해야 한다"""
        filters = self.service._build_filters(category=None, time_range=None)
        self.assertEqual(filters, [])

    def test_카테고리_시간_범위_복합_필터(self):
        """카테고리와 시간 범위를 동시에 지정하면 두 필터 모두 포함되어야 한다"""
        filters = self.service._build_filters(category="IT_science", time_range="week")
        self.assertEqual(len(filters), 2)


# ============================================================
# 하이브리드 검색 통합 테스트 (ES mock)
# ============================================================

class HybridSearchIntegrationTest(TestCase):
    """ES mock을 사용한 하이브리드 검색 통합 테스트"""

    def setUp(self):
        """테스트 초기화"""
        self.service = HybridSearchService()

    @patch.object(HybridSearchService, "_generate_query_embedding")
    @patch.object(HybridSearchService, "_search_knn")
    @patch.object(HybridSearchService, "_search_text")
    def test_하이브리드_검색_텍스트_벡터_통합(self, mock_text, mock_knn, mock_embed):
        """텍스트 + 벡터 검색 결과가 RRF로 통합되어야 한다"""
        mock_embed.return_value = [0.1] * 1536
        mock_text.return_value = [
            _make_es_hit("a", "삼성전자 실적", 10.0),
            _make_es_hit("b", "SK하이닉스 실적", 8.0),
        ]
        mock_knn.return_value = [
            _make_es_hit("b", "SK하이닉스 실적", 0.95),
            _make_es_hit("c", "반도체 동향", 0.85),
        ]

        results = self.service.search(
            keywords=["삼성전자", "실적"],
            category="economy",
            limit=10,
        )

        self.assertEqual(len(results), 3)
        # doc_b가 양쪽에 있으므로 1위
        self.assertEqual(results[0].id, "b")
        mock_text.assert_called_once()
        mock_knn.assert_called_once()

    @patch.object(HybridSearchService, "_generate_query_embedding")
    @patch.object(HybridSearchService, "_search_text")
    def test_임베딩_생성_실패_시_텍스트만_검색(self, mock_text, mock_embed):
        """임베딩 생성 실패 시 텍스트 검색 결과만 반환해야 한다"""
        mock_embed.return_value = None  # 임베딩 생성 실패
        mock_text.return_value = [
            _make_es_hit("a", "테스트 기사", 10.0),
        ]

        results = self.service.search(keywords=["테스트"])

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].id, "a")
        mock_text.assert_called_once()

    @patch.object(HybridSearchService, "_generate_query_embedding")
    @patch.object(HybridSearchService, "_search_knn")
    @patch.object(HybridSearchService, "_search_text")
    def test_ES_텍스트_실패_시_벡터_fallback_반환(self, mock_text, mock_knn, mock_embed):
        """텍스트 검색 실패 시에도 벡터 결과가 있으면 fallback 결과를 반환해야 한다."""
        mock_embed.return_value = [0.1] * 1536
        mock_text.side_effect = Exception("ES 연결 실패")
        mock_knn.return_value = [
            _make_es_hit("v1", "유사 기사", 0.91),
        ]

        results = self.service.search(keywords=["테스트"])

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].id, "v1")
        meta = self.service.get_last_search_meta()
        self.assertTrue(meta["text_failed"])
        self.assertTrue(meta["used_vector_fallback"])
        self.assertEqual(
            meta["notice_message"],
            HybridSearchService.VECTOR_FALLBACK_NOTICE,
        )

    @patch.object(HybridSearchService, "_generate_query_embedding")
    @patch.object(HybridSearchService, "_search_knn")
    @patch.object(HybridSearchService, "_search_text")
    def test_ES_텍스트_결과_없고_벡터만_있으면_notice를_설정한다(self, mock_text, mock_knn, mock_embed):
        """텍스트 검색이 0건이어도 벡터 결과가 있으면 fallback 안내를 설정해야 한다."""
        mock_embed.return_value = [0.1] * 1536
        mock_text.return_value = []
        mock_knn.return_value = [
            _make_es_hit("v2", "유사 기사", 0.88),
        ]

        results = self.service.search(keywords=["테스트"])

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].id, "v2")
        meta = self.service.get_last_search_meta()
        self.assertFalse(meta["text_failed"])
        self.assertTrue(meta["used_vector_fallback"])
        self.assertEqual(
            meta["notice_message"],
            HybridSearchService.VECTOR_FALLBACK_NOTICE,
        )

    @patch.object(HybridSearchService, "_generate_query_embedding")
    @patch.object(HybridSearchService, "_search_knn")
    @patch.object(HybridSearchService, "_search_text")
    def test_ES_텍스트_결과가_있으면_notice를_설정하지_않는다(self, mock_text, mock_knn, mock_embed):
        """텍스트 결과가 존재하면 벡터가 있어도 fallback 안내를 설정하지 않아야 한다."""
        mock_embed.return_value = [0.1] * 1536
        mock_text.return_value = [
            _make_es_hit("t1", "텍스트 기사", 10.0),
        ]
        mock_knn.return_value = [
            _make_es_hit("v3", "유사 기사", 0.87),
        ]

        results = self.service.search(keywords=["테스트"])

        self.assertTrue(len(results) > 0)
        meta = self.service.get_last_search_meta()
        self.assertFalse(meta["used_vector_fallback"])
        self.assertEqual(meta["notice_message"], "")

    @patch.object(HybridSearchService, "_generate_query_embedding")
    @patch.object(HybridSearchService, "_search_knn")
    @patch.object(HybridSearchService, "_search_text")
    def test_ES_텍스트_벡터_모두_실패_시_빈_결과_반환(self, mock_text, mock_knn, mock_embed):
        """텍스트/벡터 검색이 모두 실패하면 빈 리스트를 반환해야 한다."""
        mock_embed.return_value = [0.1] * 1536
        mock_text.side_effect = Exception("ES 연결 실패")
        mock_knn.side_effect = Exception("ES 벡터 연결 실패")

        results = self.service.search(keywords=["테스트"])

        self.assertEqual(results, [])
        meta = self.service.get_last_search_meta()
        self.assertTrue(meta["text_failed"])
        self.assertTrue(meta["vector_failed"])
        self.assertFalse(meta["used_vector_fallback"])

    def test_빈_키워드_빈_결과(self):
        """키워드가 없으면 빈 리스트를 반환해야 한다"""
        results = self.service.search(keywords=[])
        self.assertEqual(results, [])

    def test_빈_키워드_None_빈_결과(self):
        """키워드가 None이면 빈 리스트를 반환해야 한다"""
        results = self.service.search(keywords=None)
        self.assertEqual(results, [])

    @patch.object(HybridSearchService, "_search_postgresql")
    def test_키워드_없고_카테고리만_있으면_PG_fallback_검색(self, mock_pg_search):
        """키워드가 없어도 카테고리 필터가 있으면 PG fallback 검색이 가능해야 한다"""
        mock_pg_search.return_value = [
            SearchResult(
                id="pg-1",
                title="경제 기사",
                summary="요약",
                content="본문",
                url="https://example.com/pg-1",
                category="economy",
                source="테스트뉴스",
                write_date="2026-02-12",
                keywords=[],
            )
        ]

        results = self.service.search(
            keywords=[],
            category="economy",
            pg_fallback=True,
        )

        self.assertEqual(len(results), 1)
        mock_pg_search.assert_called_once_with([], "economy", None, 20)

    @patch.object(HybridSearchService, "_search_postgresql")
    def test_키워드_없고_시간필터만_있으면_PG_fallback_검색(self, mock_pg_search):
        """키워드가 없어도 시간 필터가 있으면 PG fallback 검색이 가능해야 한다"""
        mock_pg_search.return_value = [
            SearchResult(
                id="pg-2",
                title="오늘 기사",
                summary="요약",
                content="본문",
                url="https://example.com/pg-2",
                category="economy",
                source="테스트뉴스",
                write_date="2026-02-12",
                keywords=[],
            )
        ]

        results = self.service.search(
            keywords=[],
            time_range="today",
            pg_fallback=True,
        )

        self.assertEqual(len(results), 1)
        mock_pg_search.assert_called_once_with([], None, "today", 20)

    @patch.object(HybridSearchService, "_generate_query_embedding")
    @patch.object(HybridSearchService, "_search_knn")
    @patch.object(HybridSearchService, "_search_text")
    def test_결과_limit_제한(self, mock_text, mock_knn, mock_embed):
        """결과 수가 limit를 초과하지 않아야 한다"""
        mock_embed.return_value = [0.1] * 1536
        mock_text.return_value = [
            _make_es_hit(f"t{i}", f"텍스트 기사 {i}", 10.0 - i)
            for i in range(10)
        ]
        mock_knn.return_value = [
            _make_es_hit(f"k{i}", f"벡터 기사 {i}", 0.95 - i * 0.01)
            for i in range(10)
        ]

        results = self.service.search(keywords=["테스트"], limit=5)

        self.assertLessEqual(len(results), 5)

    @patch.object(HybridSearchService, "_generate_query_embedding")
    @patch.object(HybridSearchService, "_search_knn")
    @patch.object(HybridSearchService, "_search_text")
    def test_벡터_비활성화_시_텍스트만_검색(self, mock_text, mock_knn, mock_embed):
        """enable_vector=False이면 벡터 검색을 수행하지 않아야 한다"""
        mock_text.return_value = [
            _make_es_hit("a", "텍스트 기사", 10.0),
        ]

        results = self.service.search(
            keywords=["테스트"],
            enable_vector=False,
        )

        self.assertEqual(len(results), 1)
        mock_embed.assert_not_called()
        mock_knn.assert_not_called()


# ============================================================
# SearchResult 데이터 클래스 테스트
# ============================================================

class SearchResultTest(TestCase):
    """SearchResult 데이터 클래스 검증"""

    def test_기본값_초기화(self):
        """기본값으로 올바르게 초기화되어야 한다"""
        result = SearchResult(
            id="test-1",
            title="테스트 기사",
            summary="요약",
            content="본문",
            url="https://example.com",
            category="economy",
            source="테스트뉴스",
            write_date="2026-02-11",
            keywords=["테스트"],
        )
        self.assertEqual(result.text_score, 0.0)
        self.assertEqual(result.vector_score, 0.0)
        self.assertEqual(result.rrf_score, 0.0)
        self.assertEqual(result.image_url, "")

    def test_스코어_설정(self):
        """스코어를 올바르게 설정할 수 있어야 한다"""
        result = SearchResult(
            id="test-1",
            title="테스트",
            summary="요약",
            content="본문",
            url="https://example.com",
            category="economy",
            source="출처",
            write_date="2026-02-11",
            keywords=[],
            text_score=10.5,
            vector_score=0.92,
            rrf_score=0.035,
        )
        self.assertEqual(result.text_score, 10.5)
        self.assertEqual(result.vector_score, 0.92)
        self.assertEqual(result.rrf_score, 0.035)


# ============================================================
# 임베딩 생성 테스트
# ============================================================

class EmbeddingGenerationTest(TestCase):
    """쿼리 임베딩 생성 테스트"""

    def setUp(self):
        """테스트 초기화"""
        self.service = HybridSearchService()

    @override_settings(
        GMS_KEY="test-key",
        GMS_OPENAI_BASE_URL="https://gms.ssafy.io/gmsapi/api.openai.com/v1",
        GMS_EMBEDDING_MODEL="text-embedding-3-small",
        GMS_EMBEDDING_DIMENSIONS=1536,
    )
    @patch("openai.OpenAI")
    def test_GMS_임베딩_생성_성공(self, mock_openai_cls):
        """GMS(OpenAI-compatible) API로 임베딩을 정상 생성해야 한다"""
        # mock 설정
        mock_client = MagicMock()
        mock_openai_cls.return_value = mock_client
        mock_embedding = MagicMock()
        mock_embedding.embedding = [0.1] * 1536
        mock_response = MagicMock()
        mock_response.data = [mock_embedding]
        mock_client.embeddings.create.return_value = mock_response

        service = HybridSearchService()
        result = service._generate_query_embedding("삼성전자 실적")

        self.assertIsNotNone(result)
        self.assertEqual(len(result), 1536)
        mock_openai_cls.assert_called_once_with(
            api_key="test-key",
            base_url="https://gms.ssafy.io/gmsapi/api.openai.com/v1",
            timeout=5,
        )
        mock_client.embeddings.create.assert_called_once_with(
            model="text-embedding-3-small",
            input="삼성전자 실적",
            dimensions=1536,
        )

    def test_API_키_없으면_None_반환(self):
        """API 키가 없으면 None을 반환해야 한다"""
        service = HybridSearchService()
        # settings에 GMS_KEY가 없는 상태
        with self.settings(GMS_KEY=""):
            result = service._generate_query_embedding("테스트")
            self.assertIsNone(result)

    @override_settings(GMS_KEY="test-key")
    @patch("openai.OpenAI")
    def test_임베딩_API_실패_시_None_반환(self, mock_openai_cls):
        """임베딩 API 호출 실패 시 None을 반환해야 한다 (예외 전파 안 됨)"""
        mock_client = MagicMock()
        mock_openai_cls.return_value = mock_client
        mock_client.embeddings.create.side_effect = Exception("API 오류")

        service = HybridSearchService()
        result = service._generate_query_embedding("테스트")

        self.assertIsNone(result)
