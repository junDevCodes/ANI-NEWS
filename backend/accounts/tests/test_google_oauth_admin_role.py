"""Google OAuth 관리자 자동 승격 테스트."""

from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient
from unittest.mock import patch

from accounts.factories import UserFactory
from accounts.models import User


class GoogleOAuthAdminRoleTest(TestCase):
    """Google OAuth 관리자 allowlist 동작을 검증한다."""

    def setUp(self):
        self.client = APIClient()
        self.url = reverse("accounts:auth-google")

    @override_settings(GOOGLE_ADMIN_EMAILS=["ssafyaninews@gmail.com"])
    @patch("accounts.views._exchange_google_code")
    def test_allowlist_이메일_신규_로그인은_admin으로_생성된다(self, mock_exchange):
        """allowlist 이메일은 신규 생성 시 admin 권한을 부여해야 한다."""
        mock_exchange.return_value = {
            "email": "ssafyaninews@gmail.com",
            "name": "관리자",
        }

        response = self.client.post(self.url, {"code": "dummy-code"}, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        user = User.objects.get(email="ssafyaninews@gmail.com")
        self.assertEqual(user.role, User.Role.ADMIN)
        self.assertTrue(user.is_staff)

    @override_settings(GOOGLE_ADMIN_EMAILS=["ssafyaninews@gmail.com"])
    @patch("accounts.views._exchange_google_code")
    def test_allowlist_이메일_기존_user는_admin으로_승격된다(self, mock_exchange):
        """allowlist 이메일이 기존 user면 로그인 시 admin으로 승격해야 한다."""
        user = UserFactory(email="ssafyaninews@gmail.com")
        self.assertEqual(user.role, User.Role.USER)

        mock_exchange.return_value = {
            "email": "ssafyaninews@gmail.com",
            "name": "관리자",
        }

        response = self.client.post(self.url, {"code": "dummy-code"}, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        user.refresh_from_db()
        self.assertEqual(user.role, User.Role.ADMIN)
        self.assertTrue(user.is_staff)

    @override_settings(GOOGLE_ADMIN_EMAILS=["ssafyaninews@gmail.com"])
    @patch("accounts.views._exchange_google_code")
    def test_allowlist_외_이메일은_user를_유지한다(self, mock_exchange):
        """allowlist 외 이메일은 기존 정책대로 user 권한을 유지해야 한다."""
        mock_exchange.return_value = {
            "email": "normal-user@gmail.com",
            "name": "일반유저",
        }

        response = self.client.post(self.url, {"code": "dummy-code"}, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        user = User.objects.get(email="normal-user@gmail.com")
        self.assertEqual(user.role, User.Role.USER)
        self.assertFalse(user.is_staff)

    @override_settings(GOOGLE_ADMIN_EMAILS=[])
    @patch("accounts.views._exchange_google_code")
    def test_allowlist가_비어있으면_admin_승격이_발생하지_않는다(self, mock_exchange):
        """allowlist가 비어 있으면 관리자 자동 승격이 발생하지 않아야 한다."""
        mock_exchange.return_value = {
            "email": "ssafyaninews@gmail.com",
            "name": "관리자",
        }

        response = self.client.post(self.url, {"code": "dummy-code"}, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        user = User.objects.get(email="ssafyaninews@gmail.com")
        self.assertEqual(user.role, User.Role.USER)
        self.assertFalse(user.is_staff)

    @override_settings(GOOGLE_ADMIN_EMAILS=["ssafyaninews@gmail.com"])
    @patch("accounts.views._exchange_google_code")
    def test_allowlist_이메일은_대소문자와_무관하게_admin으로_승격한다(self, mock_exchange):
        """이메일 대소문자가 달라도 allowlist 매칭 시 admin으로 승격해야 한다."""
        user = UserFactory(email="ssafyaninews@gmail.com")
        self.assertEqual(user.role, User.Role.USER)

        mock_exchange.return_value = {
            "email": "SSAFYANINEWS@GMAIL.COM",
            "name": "관리자",
        }

        response = self.client.post(self.url, {"code": "dummy-code"}, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        user.refresh_from_db()
        self.assertEqual(user.role, User.Role.ADMIN)
        self.assertTrue(user.is_staff)
