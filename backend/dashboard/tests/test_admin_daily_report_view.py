"""관리자 일일 리포트 API 테스트."""

from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from accounts.factories import AdminUserFactory, UserFactory
from dashboard.models import DailyReportSnapshot


class AdminDailyReportViewTest(TestCase):
    """GET /api/v1/dashboard/admin/daily 테스트."""

    def setUp(self):
        self.client = APIClient()
        self.url = reverse("dashboard:dashboard-admin-daily")
        self.admin = AdminUserFactory()
        self.user = UserFactory()

    def test_미인증_요청은_401을_반환한다(self):
        response = self.client.get(self.url, {"date": "2025-10-10"})
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_관리자_아닌_사용자는_403을_반환한다(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url, {"date": "2025-10-10"})
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_date_파라미터가_없으면_400을_반환한다(self):
        self.client.force_authenticate(user=self.admin)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(response.data["success"])
        self.assertEqual(response.data["error"]["code"], "VALIDATION_ERROR")

    def test_date_형식이_잘못되면_400을_반환한다(self):
        self.client.force_authenticate(user=self.admin)
        response = self.client.get(self.url, {"date": "20251010"})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(response.data["success"])
        self.assertEqual(response.data["error"]["code"], "VALIDATION_ERROR")

    def test_리포트가_없으면_exists_false를_반환한다(self):
        self.client.force_authenticate(user=self.admin)
        response = self.client.get(self.url, {"date": "2025-10-10"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        self.assertEqual(response.data["data"]["date"], "2025-10-10")
        self.assertFalse(response.data["data"]["exists"])
        self.assertIsNone(response.data["data"]["report"])

    def test_리포트가_있으면_payload를_반환한다(self):
        DailyReportSnapshot.objects.create(
            report_date="2025-10-10",
            payload={
                "report_date": "2025-10-10",
                "total_articles": 100,
                "top_keywords": [{"keyword": "AI", "count": 12}],
            },
            analysis_engine="spark",
            total_articles=100,
        )

        self.client.force_authenticate(user=self.admin)
        response = self.client.get(self.url, {"date": "2025-10-10"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        self.assertTrue(response.data["data"]["exists"])
        self.assertEqual(
            response.data["data"]["report"]["top_keywords"][0]["keyword"],
            "AI",
        )
