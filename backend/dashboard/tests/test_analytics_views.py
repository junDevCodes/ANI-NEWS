"""Analytics Overview API 엔드포인트 테스트

GET /api/v1/analytics/overview 에 대한 BDD 테스트 14개를 정의합니다.
"""

from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from accounts.factories import UserFactory
from articles.factories import (
    ArticleFactory,
    ArticleKeywordFactory,
    CategoryFactory,
    KeywordFactory,
    ReadInteractionFactory,
)


# ============================================================
# Analytics Overview 뷰 테스트
# ============================================================


class AnalyticsOverviewViewTest(TestCase):
    """GET /api/v1/analytics/overview 분석 개요 조회 테스트"""

    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.url = reverse("analytics:analytics-overview")
        self.user = UserFactory()

    def tearDown(self):
        cache.clear()

    # --------------------------------------------------------
    # 1. 인증
    # --------------------------------------------------------

    def test_미인증_사용자_401(self):
        """미인증 사용자는 401을 반환받는다"""
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    # --------------------------------------------------------
    # 2. 기본 응답 구조
    # --------------------------------------------------------

    def test_인증_사용자_200_응답_구조(self):
        """인증 사용자는 200과 4개 섹션(summary, interestDistribution, timeline, keywordCloud)을 받는다"""
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        data = response.data["data"]
        self.assertIn("summary", data)
        self.assertIn("interestDistribution", data)
        self.assertIn("timeline", data)
        self.assertIn("keywordCloud", data)

    def test_빈_데이터_사용자(self):
        """데이터가 없는 새 사용자도 정상 응답 (모든 필드 0 또는 빈 배열)"""
        new_user = UserFactory()
        self.client.force_authenticate(user=new_user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data["data"]
        self.assertEqual(data["summary"]["monthlyArticleCount"], 0)
        self.assertIsNone(data["summary"]["topCategory"])
        self.assertEqual(data["summary"]["totalReadingMinutes"], 0)
        self.assertEqual(data["interestDistribution"], [])
        self.assertEqual(data["timeline"], [])
        self.assertEqual(data["keywordCloud"], [])

    # --------------------------------------------------------
    # 3. Summary 섹션
    # --------------------------------------------------------

    def test_monthlyArticleCount_이번달_읽은_기사수(self):
        """monthlyArticleCount는 이번 달 read 기사 수를 반환한다"""
        # 기사 3개 읽기
        for i in range(3):
            article = ArticleFactory(url=f"https://analytics.test/monthly/{i}")
            ReadInteractionFactory(user=self.user, article=article)
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url)
        self.assertEqual(response.data["data"]["summary"]["monthlyArticleCount"], 3)

    def test_topCategory_최다_카테고리(self):
        """topCategory는 read 기반 최다 카테고리를 반환한다"""
        cat_tech = CategoryFactory(code="analytics_tech", name="기술")
        cat_econ = CategoryFactory(code="analytics_econ", name="경제")
        # 기술 2개, 경제 1개 읽기
        for i in range(2):
            article = ArticleFactory(
                category=cat_tech, url=f"https://analytics.test/tech/{i}"
            )
            ReadInteractionFactory(user=self.user, article=article)
        article_econ = ArticleFactory(
            category=cat_econ, url="https://analytics.test/econ/0"
        )
        ReadInteractionFactory(user=self.user, article=article_econ)
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url)
        self.assertEqual(response.data["data"]["summary"]["topCategory"], "기술")

    def test_totalReadingMinutes_content_길이_기반(self):
        """totalReadingMinutes는 content 길이 합산 / 500 으로 추정한다"""
        # 1000자 기사 → 2분
        article = ArticleFactory(
            content="가" * 1000, url="https://analytics.test/reading/0"
        )
        ReadInteractionFactory(user=self.user, article=article)
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url)
        self.assertEqual(response.data["data"]["summary"]["totalReadingMinutes"], 2)

    # --------------------------------------------------------
    # 4. Interest Distribution 섹션
    # --------------------------------------------------------

    def test_interestDistribution_ratio_합계_100(self):
        """interestDistribution의 ratio 합계는 100이어야 한다"""
        cat_a = CategoryFactory(code="analytics_a", name="A분류")
        cat_b = CategoryFactory(code="analytics_b", name="B분류")
        for i in range(3):
            ReadInteractionFactory(
                user=self.user,
                article=ArticleFactory(
                    category=cat_a, url=f"https://analytics.test/dist_a/{i}"
                ),
            )
        for i in range(2):
            ReadInteractionFactory(
                user=self.user,
                article=ArticleFactory(
                    category=cat_b, url=f"https://analytics.test/dist_b/{i}"
                ),
            )
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url)
        dist = response.data["data"]["interestDistribution"]
        self.assertEqual(sum(item["ratio"] for item in dist), 100)

    def test_interestDistribution_color_포함(self):
        """interestDistribution 각 항목에 #HEX color가 포함된다"""
        cat = CategoryFactory(code="analytics_color", name="색상테스트")
        article = ArticleFactory(category=cat, url="https://analytics.test/color/0")
        ReadInteractionFactory(user=self.user, article=article)
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url)
        dist = response.data["data"]["interestDistribution"]
        self.assertTrue(len(dist) > 0)
        for item in dist:
            self.assertTrue(
                item["color"].startswith("#"),
                f"color가 #으로 시작해야 함: {item['color']}",
            )

    # --------------------------------------------------------
    # 5. Timeline 섹션
    # --------------------------------------------------------

    def test_timeline_최신순_정렬(self):
        """timeline은 최신순으로 정렬된다"""
        from django.utils import timezone
        import datetime

        article1 = ArticleFactory(url="https://analytics.test/timeline/1")
        article2 = ArticleFactory(url="https://analytics.test/timeline/2")
        # article1을 먼저 읽고 article2를 나중에 읽음
        r1 = ReadInteractionFactory(user=self.user, article=article1)
        r2 = ReadInteractionFactory(user=self.user, article=article2)
        # 시간차 부여 (auto_now_add 우회)
        from articles.models import UserArticleInteraction

        UserArticleInteraction.objects.filter(pk=r1.pk).update(
            interaction_date=timezone.now() - datetime.timedelta(hours=1)
        )
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url)
        timeline = response.data["data"]["timeline"]
        self.assertEqual(len(timeline), 2)
        # 최신(article2)이 먼저
        self.assertEqual(timeline[0]["id"], article2.id)
        self.assertEqual(timeline[1]["id"], article1.id)

    def test_timeline_필드_구조(self):
        """timeline 각 항목에 id, title, category, readDurationMinutes, viewedAt, thumbnailUrl이 포함된다"""
        cat = CategoryFactory(code="analytics_tl", name="타임라인카테고리")
        article = ArticleFactory(
            category=cat,
            content="가" * 500,
            url="https://analytics.test/tl_fields/0",
        )
        ReadInteractionFactory(user=self.user, article=article)
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url)
        timeline = response.data["data"]["timeline"]
        self.assertEqual(len(timeline), 1)
        item = timeline[0]
        self.assertIn("id", item)
        self.assertIn("title", item)
        self.assertIn("category", item)
        self.assertIn("readDurationMinutes", item)
        self.assertIn("viewedAt", item)
        self.assertIn("thumbnailUrl", item)
        self.assertEqual(item["category"], "타임라인카테고리")
        self.assertEqual(item["readDurationMinutes"], 1)  # 500자 / 500 = 1분

    # --------------------------------------------------------
    # 6. Keyword Cloud 섹션
    # --------------------------------------------------------

    def test_keywordCloud_weight_범위(self):
        """keywordCloud의 weight는 1~12 범위여야 한다"""
        article = ArticleFactory(url="https://analytics.test/kw/0")
        ReadInteractionFactory(user=self.user, article=article)
        # 키워드 여러 개 연결
        for i in range(5):
            kw = KeywordFactory(name=f"분석키워드{i}")
            ArticleKeywordFactory(article=article, keyword=kw)
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url)
        cloud = response.data["data"]["keywordCloud"]
        self.assertTrue(len(cloud) > 0)
        for item in cloud:
            self.assertGreaterEqual(item["weight"], 1)
            self.assertLessEqual(item["weight"], 12)

    def test_keywordCloud_빈_배열(self):
        """키워드가 없는 기사만 읽은 경우 빈 배열을 반환한다"""
        article = ArticleFactory(url="https://analytics.test/kw_empty/0")
        ReadInteractionFactory(user=self.user, article=article)
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url)
        self.assertEqual(response.data["data"]["keywordCloud"], [])

    # --------------------------------------------------------
    # 7. 캐시 & 격리
    # --------------------------------------------------------

    def test_캐시_적중(self):
        """두 번째 요청은 캐시에서 반환된다"""
        article = ArticleFactory(url="https://analytics.test/cache/0")
        ReadInteractionFactory(user=self.user, article=article)
        self.client.force_authenticate(user=self.user)
        # 첫 번째 요청 (캐시 미스)
        response1 = self.client.get(self.url)
        self.assertEqual(response1.status_code, status.HTTP_200_OK)
        # 새 기사 추가 (캐시되어 있으므로 반영 안 됨)
        article2 = ArticleFactory(url="https://analytics.test/cache/1")
        ReadInteractionFactory(user=self.user, article=article2)
        # 두 번째 요청 (캐시 적중 → 여전히 1개)
        response2 = self.client.get(self.url)
        self.assertEqual(
            response2.data["data"]["summary"]["monthlyArticleCount"],
            response1.data["data"]["summary"]["monthlyArticleCount"],
        )

    def test_다른_사용자_데이터_격리(self):
        """다른 사용자의 데이터는 포함되지 않는다"""
        other_user = UserFactory()
        article = ArticleFactory(url="https://analytics.test/isolation/0")
        ReadInteractionFactory(user=other_user, article=article)
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url)
        self.assertEqual(response.data["data"]["summary"]["monthlyArticleCount"], 0)
        self.assertEqual(response.data["data"]["timeline"], [])
