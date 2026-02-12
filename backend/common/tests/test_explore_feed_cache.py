from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient

from articles.factories import ArticleFactory, CategoryFactory
from common.cache import TTL_EXPLORE_FEED, cache_get, explore_feed_key


class ExploreFeedCacheTest(TestCase):
    """탐색 피드 캐시 동작 검증"""

    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.category = CategoryFactory(code="economy", name="경제")
        ArticleFactory.create_batch(3, category=self.category)

    def test_비인증_탐색_피드가_캐시되어야_한다(self):
        res1 = self.client.get("/api/v1/articles/explore", {"tab": "recommended", "page_size": 12})
        self.assertEqual(res1.status_code, 200)

        key = explore_feed_key(0, "recommended", "", 1, 12)
        cached = cache_get(key)
        self.assertIsNotNone(cached)
        self.assertIn("data", cached)
        self.assertIn("pagination", cached)

        res2 = self.client.get("/api/v1/articles/explore", {"tab": "recommended", "page_size": 12})
        self.assertEqual(res2.status_code, 200)
        self.assertEqual(res1.json()["data"], res2.json()["data"])

    def test_탐색_피드_ttl은_3분이어야_한다(self):
        self.assertEqual(TTL_EXPLORE_FEED, 180)

