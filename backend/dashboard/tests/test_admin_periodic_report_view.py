"""관리자 기간 리포트 API 테스트."""

import datetime

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from accounts.factories import AdminUserFactory, UserFactory
from articles.factories import (
    ArticleFactory,
    ArticleKeywordFactory,
    CategoryFactory,
    KeywordFactory,
    SourceFactory,
)
from articles.models import Article
from dashboard.models import PeriodicReportSnapshot


class AdminPeriodicReportViewTest(TestCase):
    """GET /api/v1/dashboard/admin/periodic 테스트."""

    def setUp(self):
        self.client = APIClient()
        self.url = reverse("dashboard:dashboard-admin-periodic")
        self.admin = AdminUserFactory()
        self.user = UserFactory()

    def test_미인증_요청은_401을_반환한다(self):
        response = self.client.get(self.url, {"period": "week", "date": "2025-10-10"})
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_관리자_아닌_사용자는_403을_반환한다(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url, {"period": "week", "date": "2025-10-10"})
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_기간_파라미터_오류면_400을_반환한다(self):
        self.client.force_authenticate(user=self.admin)
        response = self.client.get(self.url, {"period": "daily", "date": "2025-10-10"})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(response.data["success"])

    def test_스냅샷이_없어도_월간_실시간_리포트를_반환한다(self):
        category = CategoryFactory(name="기술")
        source = SourceFactory(name="테크소스")
        first = ArticleFactory(
            category=category,
            source=source,
            url="https://periodic-report.test/1",
        )
        second = ArticleFactory(
            category=category,
            source=source,
            url="https://periodic-report.test/2",
        )
        Article.objects.filter(id=first.id).update(
            created_at=timezone.make_aware(datetime.datetime(2025, 10, 3, 10, 0, 0))
        )
        Article.objects.filter(id=second.id).update(
            created_at=timezone.make_aware(datetime.datetime(2025, 10, 18, 21, 0, 0))
        )
        keyword = KeywordFactory(name="반도체")
        ArticleKeywordFactory(article=first, keyword=keyword)
        ArticleKeywordFactory(article=second, keyword=keyword)

        self.client.force_authenticate(user=self.admin)
        response = self.client.get(self.url, {"period": "month", "date": "2025-10-10"})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        self.assertTrue(response.data["data"]["exists"])
        self.assertEqual(response.data["data"]["period_start"], "2025-10-01")
        self.assertEqual(response.data["data"]["period_end"], "2025-10-31")
        self.assertEqual(response.data["data"]["report"]["total_articles"], 2)
        self.assertEqual(
            response.data["data"]["report"]["top_keywords"][0]["keyword"],
            "반도체",
        )

    def test_스냅샷이_있으면_payload를_반환한다(self):
        PeriodicReportSnapshot.objects.create(
            period_type="week",
            period_start="2025-10-06",
            period_end="2025-10-12",
            payload={"period_type": "week", "total_articles": 777},
            analysis_engine="rollup",
            total_articles=777,
        )
        self.client.force_authenticate(user=self.admin)
        response = self.client.get(self.url, {"period": "week", "date": "2025-10-10"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        self.assertTrue(response.data["data"]["exists"])
        self.assertEqual(response.data["data"]["report"]["total_articles"], 777)

    def test_returns_realtime_year_report_when_snapshot_missing(self):
        category = CategoryFactory(name="economy")
        source = SourceFactory(name="reuters")
        article = ArticleFactory(
            category=category,
            source=source,
            url="https://periodic-report.test/year-1",
        )
        Article.objects.filter(id=article.id).update(
            created_at=timezone.make_aware(datetime.datetime(2025, 1, 15, 9, 30, 0))
        )
        keyword = KeywordFactory(name="interest")
        ArticleKeywordFactory(article=article, keyword=keyword)

        self.client.force_authenticate(user=self.admin)
        response = self.client.get(self.url, {"period": "year", "date": "2025-07-20"})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        self.assertTrue(response.data["data"]["exists"])
        self.assertEqual(response.data["data"]["period_start"], "2025-01-01")
        self.assertEqual(response.data["data"]["period_end"], "2025-12-31")
        self.assertEqual(response.data["data"]["report"]["total_articles"], 1)
        self.assertEqual(
            response.data["data"]["report"]["top_keywords"][0]["keyword"],
            "interest",
        )
