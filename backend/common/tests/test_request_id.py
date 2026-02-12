from django.test import TestCase
from rest_framework.test import APIClient


class RequestIdMiddlewareTests(TestCase):
    """Request ID 위생 처리와 전달을 검증합니다."""

    def setUp(self):
        self.client = APIClient()

    def test_request_id_header_is_sanitized(self):
        response = self.client.get(
            "/api/v1/health/live/",
            HTTP_X_REQUEST_ID="req<script>-123",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["X-Request-ID"], "reqscript-123")

    def test_request_id_is_created_when_missing(self):
        response = self.client.get("/api/v1/health/live/")

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response["X-Request-ID"].startswith("req_"))

