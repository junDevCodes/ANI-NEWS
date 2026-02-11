"""
캐싱 전략 테스트

Redis/LocMem 캐시를 통한 응답 캐싱, 캐시 무효화,
Redis 미사용 시 graceful fallback을 검증합니다.
"""

import warnings
from unittest.mock import patch

from django.core.cache import cache
from django.core.cache.backends.base import CacheKeyWarning
from django.test import TestCase
from rest_framework.test import APIClient

from articles.factories import ArticleFactory, CategoryFactory
from common.cache import (
    TTL_ARTICLE_LIST,
    TTL_MARKET_INDICES,
    TTL_TRENDING_STOCKS,
    article_list_key,
    cache_delete,
    cache_get,
    cache_set,
    categories_key,
    invalidate_article_caches,
    invalidate_market_caches,
    market_indices_key,
    trending_stocks_key,
)


class CacheHelperTest(TestCase):
    """캐시 헬퍼 함수 테스트"""

    def setUp(self):
        cache.clear()

    def test_캐시_키_생성_기사목록(self):
        """기사 목록 캐시 키가 올바르게 생성되어야 한다"""
        key = article_list_key("economy", "latest", 1, 10)
        self.assertIn("ani", key)
        self.assertIn("articles", key)
        self.assertIn("economy", key)
        self.assertIn("latest", key)

    def test_캐시_키_생성_시장지수(self):
        """시장 지수 캐시 키가 올바르게 생성되어야 한다"""
        key = market_indices_key()
        self.assertIn("market", key)
        self.assertIn("indices", key)

    def test_캐시_키_생성_트렌딩(self):
        """트렌딩 종목 캐시 키가 올바르게 생성되어야 한다"""
        key = trending_stocks_key(10)
        self.assertIn("trending", key)
        self.assertIn("10", key)

    def test_캐시_키_특수문자_입력_안전화(self):
        """사용자 입력값이 들어와도 캐시 키가 안전하고 CacheKeyWarning이 없어야 한다"""
        payload = "'; DELETE FROM mynews_article; --"
        with warnings.catch_warnings(record=True) as captured:
            warnings.simplefilter("always")
            key = article_list_key(payload, "latest", 1, 10)
            cache_set(key, {"ok": True}, 60)

        self.assertNotIn(payload, key)
        self.assertTrue(key.startswith("ani:"))
        self.assertLessEqual(len(key), 180)
        cache_key_warnings = [
            warning for warning in captured
            if issubclass(warning.category, CacheKeyWarning)
        ]
        self.assertEqual(cache_key_warnings, [])

    def test_캐시_키_초장문_입력_안전화(self):
        """초장문 입력으로도 캐시 키 길이가 제한되어야 한다"""
        long_category = "A" * 1000
        key = article_list_key(long_category, "latest", 1, 10)
        self.assertLessEqual(len(key), 180)

    def test_캐시_저장_및_조회(self):
        """cache_set 후 cache_get으로 데이터를 조회할 수 있어야 한다"""
        cache_set("test:key", {"data": "value"}, 60)
        result = cache_get("test:key")
        self.assertEqual(result, {"data": "value"})

    def test_캐시_미존재_키_조회(self):
        """존재하지 않는 키 조회 시 None을 반환해야 한다"""
        result = cache_get("nonexistent:key")
        self.assertIsNone(result)

    def test_캐시_삭제(self):
        """cache_delete로 캐시를 삭제할 수 있어야 한다"""
        cache_set("test:delete", "value", 60)
        cache_delete("test:delete")
        result = cache_get("test:delete")
        self.assertIsNone(result)

    def test_캐시_조회_실패시_None_반환(self):
        """캐시 백엔드 오류 시 None을 반환해야 한다 (graceful fallback)"""
        with patch("common.cache.cache.get", side_effect=ConnectionError("Redis down")):
            result = cache_get("test:key")
        self.assertIsNone(result)

    def test_캐시_저장_실패시_예외_무시(self):
        """캐시 백엔드 오류 시 조용히 넘어가야 한다"""
        with patch("common.cache.cache.set", side_effect=ConnectionError("Redis down")):
            # 예외가 발생하지 않아야 한다
            cache_set("test:key", "value", 60)

    def test_캐시_삭제_실패시_예외_무시(self):
        """캐시 삭제 실패 시 조용히 넘어가야 한다"""
        with patch("common.cache.cache.delete", side_effect=ConnectionError("Redis down")):
            cache_delete("test:key")


class CacheInvalidationTest(TestCase):
    """캐시 무효화 테스트"""

    def setUp(self):
        cache.clear()

    def test_기사_캐시_무효화(self):
        """invalidate_article_caches 후 동일 파라미터의 캐시 키가 달라져야 한다 (버전 키 전략)"""
        # 캐시 설정
        key_before = article_list_key("전체", "latest", 1, 10)
        cache_set(key_before, {"cached": True}, 300)
        self.assertIsNotNone(cache_get(key_before))

        # 무효화 → 버전 증가
        invalidate_article_caches()

        # 같은 파라미터로 키를 재생성하면 버전이 달라 다른 키가 됨
        key_after = article_list_key("전체", "latest", 1, 10)
        self.assertNotEqual(key_before, key_after)
        self.assertIsNone(cache_get(key_after))

    def test_시장_캐시_무효화(self):
        """invalidate_market_caches 후 동일 파라미터의 캐시 키가 달라져야 한다"""
        idx_key_before = market_indices_key()
        trend_key_before = trending_stocks_key(10)
        cache_set(idx_key_before, {"indices": []}, 600)
        cache_set(trend_key_before, {"stocks": []}, 600)

        invalidate_market_caches()

        # 버전 증가로 새 키는 이전과 다름
        idx_key_after = market_indices_key()
        trend_key_after = trending_stocks_key(10)
        self.assertIsNone(cache_get(idx_key_after))
        self.assertIsNone(cache_get(trend_key_after))


class ArticleListCacheViewTest(TestCase):
    """기사 목록 뷰 캐싱 통합 테스트"""

    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.category = CategoryFactory(code="economy", name="경제")

    def test_비인증_기사목록_캐시_HIT(self):
        """비인증 사용자의 기사 목록이 캐싱되어야 한다"""
        ArticleFactory.create_batch(3, category=self.category)

        # 첫 번째 요청 → 캐시 MISS
        res1 = self.client.get("/api/v1/articles/", {"category": "economy", "sort": "latest"})
        self.assertEqual(res1.status_code, 200)

        # 캐시에 데이터가 저장되었는지 확인
        key = article_list_key("economy", "latest", 1, 10)
        cached = cache_get(key)
        self.assertIsNotNone(cached)

        # 두 번째 요청 → 캐시 HIT (기사 데이터 동일)
        res2 = self.client.get("/api/v1/articles/", {"category": "economy", "sort": "latest"})
        self.assertEqual(res2.status_code, 200)
        # 기사 데이터 비교 (request_id, timestamp 제외)
        self.assertEqual(res1.data["data"], res2.data["data"])

    def test_기사_생성_후_캐시_무효화(self):
        """기사 생성 후 목록 캐시가 무효화되어야 한다 (버전 키 전략)"""
        key_before = article_list_key("전체", "latest", 1, 10)
        cache_set(key_before, {"old_data": True}, 300)
        self.assertIsNotNone(cache_get(key_before))

        # 기사 생성 시 캐시 무효화 호출 → 버전 증가
        invalidate_article_caches()

        # 같은 파라미터로 키를 재생성하면 새 버전의 키 → cache miss
        key_after = article_list_key("전체", "latest", 1, 10)
        self.assertIsNone(cache_get(key_after))


class MarketCacheViewTest(TestCase):
    """시장 뷰 캐싱 통합 테스트"""

    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def test_시장지수_캐시_HIT(self):
        """시장 지수 API가 캐싱되어야 한다"""
        res1 = self.client.get("/api/v1/market/indices")
        self.assertEqual(res1.status_code, 200)

        # 직렬화된 데이터가 캐시에 저장되어야 한다
        cached = cache_get(market_indices_key())
        self.assertIsNotNone(cached)
        self.assertIsInstance(cached, list)

        # 두 번째 요청도 성공해야 한다
        res2 = self.client.get("/api/v1/market/indices")
        self.assertEqual(res2.status_code, 200)
        self.assertEqual(res1.data["data"], res2.data["data"])

    def test_트렌딩_종목_캐시_HIT(self):
        """트렌딩 종목 API가 캐싱되어야 한다"""
        res1 = self.client.get("/api/v1/market/trending")
        self.assertEqual(res1.status_code, 200)

        cached = cache_get(trending_stocks_key(10))
        self.assertIsNotNone(cached)
        self.assertIsInstance(cached, list)


class TTLConstantTest(TestCase):
    """TTL 상수 검증 테스트"""

    def test_기사목록_TTL_5분(self):
        """기사 목록 TTL이 5분(300초)이어야 한다"""
        self.assertEqual(TTL_ARTICLE_LIST, 300)

    def test_시장지수_TTL_10분(self):
        """시장 지수 TTL이 10분(600초)이어야 한다"""
        self.assertEqual(TTL_MARKET_INDICES, 600)

    def test_트렌딩_종목_TTL_10분(self):
        """트렌딩 종목 TTL이 10분(600초)이어야 한다"""
        self.assertEqual(TTL_TRENDING_STOCKS, 600)
