"""관리자 리포트 비동기 생성 API 테스트."""

from unittest.mock import MagicMock, patch

import requests
from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from accounts.factories import AdminUserFactory, UserFactory


class AdminReportGenerateViewTest(TestCase):
    """POST /api/v1/dashboard/admin/report/generate 테스트."""

    def setUp(self):
        self.client = APIClient()
        self.url = reverse("dashboard:dashboard-admin-report-generate")
        self.admin = AdminUserFactory()
        self.user = UserFactory()

    def test_미인증_요청은_401을_반환한다(self):
        response = self.client.post(
            self.url,
            {"period": "week", "date": "2025-10-10"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_관리자가_아닌_사용자는_403을_반환한다(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.post(
            self.url,
            {"period": "week", "date": "2025-10-10"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_period_유효성_오류는_400을_반환한다(self):
        self.client.force_authenticate(user=self.admin)
        response = self.client.post(
            self.url,
            {"period": "invalid", "date": "2025-10-10"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(response.data["success"])
        self.assertEqual(response.data["error"]["code"], "VALIDATION_ERROR")

    @override_settings(
        AIRFLOW_API_URL="http://airflow-webserver:8080",
        AIRFLOW_API_USERNAME="admin",
        AIRFLOW_API_PASSWORD="admin",
        AIRFLOW_DAG_REPORT_GENERATE_ID="report_generate_dag",
    )
    @patch("dashboard.views.requests.post")
    def test_요청_성공시_202_queued를_반환한다(self, mock_post):
        self.client.force_authenticate(user=self.admin)
        mock_post.return_value = MagicMock(status_code=201, text="created")

        response = self.client.post(
            self.url,
            {
                "period": "month",
                "date": "2025-10-10",
                "use_db": True,
                "use_spark": False,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_202_ACCEPTED)
        self.assertTrue(response.data["success"])
        self.assertEqual(response.data["data"]["period"], "month")
        self.assertEqual(response.data["data"]["date"], "2025-10-10")
        self.assertEqual(response.data["data"]["dag_run_id"], "report-month-20251010")
        self.assertEqual(response.data["data"]["status"], "queued")
        mock_post.assert_called_once()

        called_kwargs = mock_post.call_args.kwargs
        self.assertEqual(called_kwargs["json"]["conf"]["period"], "month")
        self.assertEqual(called_kwargs["json"]["conf"]["report_date"], "2025-10-10")
        self.assertTrue(called_kwargs["json"]["conf"]["use_db"])
        self.assertFalse(called_kwargs["json"]["conf"]["use_spark"])

    @override_settings(
        AIRFLOW_API_URL="http://airflow-webserver:8080",
        AIRFLOW_API_USERNAME="admin",
        AIRFLOW_API_PASSWORD="admin",
        AIRFLOW_DAG_REPORT_GENERATE_ID="report_generate_dag",
    )
    @patch("dashboard.views.requests.post")
    def test_중복_run은_200_already_queued를_반환한다(self, mock_post):
        self.client.force_authenticate(user=self.admin)
        mock_post.return_value = MagicMock(status_code=409, text="conflict")

        response = self.client.post(
            self.url,
            {"period": "year", "date": "2025-10-10"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        self.assertEqual(response.data["data"]["status"], "already_queued")

    @override_settings(
        AIRFLOW_API_URL="http://airflow-webserver:8080",
        AIRFLOW_API_USERNAME="admin",
        AIRFLOW_API_PASSWORD="admin",
        AIRFLOW_DAG_REPORT_GENERATE_ID="report_generate_dag",
    )
    @patch("dashboard.views.requests.post", side_effect=requests.RequestException("boom"))
    def test_airflow_연결_오류는_502를_반환한다(self, _mock_post):
        self.client.force_authenticate(user=self.admin)
        response = self.client.post(
            self.url,
            {"period": "week", "date": "2025-10-10"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_502_BAD_GATEWAY)
        self.assertFalse(response.data["success"])
        self.assertEqual(response.data["error"]["code"], "AIRFLOW_UNAVAILABLE")
