"""관리자 기간 리포트 API 테스트."""

from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from accounts.factories import AdminUserFactory, UserFactory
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

    def test_스냅샷이_없으면_exists_false를_반환한다(self):
        self.client.force_authenticate(user=self.admin)
        response = self.client.get(self.url, {"period": "week", "date": "2025-10-10"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        self.assertFalse(response.data["data"]["exists"])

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
