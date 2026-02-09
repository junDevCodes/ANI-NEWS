"""accounts 인증 API 테스트"""

from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.factories import UserFactory
from accounts.models import User


class RegisterViewTest(TestCase):
    """POST /api/v1/auth/register 테스트"""

    def setUp(self):
        self.client = APIClient()
        self.url = reverse("accounts:auth-register")
        self.valid_data = {
            "email": "new@test.com",
            "password": "Test1234!",
            "password_confirm": "Test1234!",
            "nickname": "신규유저",
        }

    def test_회원가입_성공(self):
        response = self.client.post(self.url, self.valid_data, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(User.objects.filter(email="new@test.com").exists())

    def test_중복_이메일_회원가입_실패(self):
        UserFactory(email="new@test.com")
        response = self.client.post(self.url, self.valid_data, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class LoginViewTest(TestCase):
    """POST /api/v1/auth/login 테스트"""

    def setUp(self):
        self.client = APIClient()
        self.url = reverse("accounts:auth-login")
        self.user = UserFactory(email="login@test.com")

    def test_로그인_성공(self):
        response = self.client.post(
            self.url,
            {"email": "login@test.com", "password": "Test1234!"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        tokens = data["data"].get("tokens", data["data"])
        self.assertIn("access_token", tokens)
        self.assertIn("refresh_token", tokens)

    def test_비활성_계정_로그인_실패(self):
        self.user.is_active = False
        self.user.save(update_fields=["is_active"])

        response = self.client.post(
            self.url,
            {"email": "login@test.com", "password": "Test1234!"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_잘못된_비밀번호_로그인_실패(self):
        response = self.client.post(
            self.url,
            {"email": "login@test.com", "password": "Wrong1234!"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_5회_실패_후_계정_잠금(self):
        for _ in range(5):
            self.client.post(
                self.url,
                {"email": "login@test.com", "password": "Wrong1234!"},
                format="json",
            )

        response = self.client.post(
            self.url,
            {"email": "login@test.com", "password": "Test1234!"},
            format="json",
        )
        self.assertIn(response.status_code, [status.HTTP_401_UNAUTHORIZED, 423])

        self.user.refresh_from_db()
        self.assertIsNotNone(self.user.locked_until)
        self.assertGreaterEqual(self.user.failed_login_count, 5)

    def test_잠금_해제_후_로그인_성공(self):
        self.user.failed_login_count = 5
        self.user.locked_until = timezone.now() - timedelta(minutes=1)
        self.user.save(update_fields=["failed_login_count", "locked_until"])

        response = self.client.post(
            self.url,
            {"email": "login@test.com", "password": "Test1234!"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)


class LogoutViewTest(TestCase):
    """POST /api/v1/auth/logout 테스트"""

    def setUp(self):
        self.client = APIClient()
        self.url = reverse("accounts:auth-logout")
        self.user = UserFactory()
        self.refresh = RefreshToken.for_user(self.user)
        self.client.force_authenticate(user=self.user)

    def test_로그아웃_성공(self):
        response = self.client.post(
            self.url,
            {"refresh_token": str(self.refresh)},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_refresh_token_미전달_실패(self):
        response = self.client.post(self.url, {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class TokenRefreshViewTest(TestCase):
    """POST /api/v1/auth/token/refresh 테스트"""

    def setUp(self):
        self.client = APIClient()
        self.url = reverse("accounts:auth-token-refresh")
        self.user = UserFactory()
        self.refresh = RefreshToken.for_user(self.user)

    def test_토큰_갱신_성공(self):
        response = self.client.post(
            self.url,
            {"refresh_token": str(self.refresh)},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        tokens = data["data"].get("tokens", data["data"])
        self.assertIn("access_token", tokens)
        self.assertIn("refresh_token", tokens)
        self.assertNotEqual(tokens["refresh_token"], str(self.refresh))

    def test_잘못된_토큰_갱신_실패(self):
        response = self.client.post(
            self.url,
            {"refresh_token": "invalid-token"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_토큰_미전달_갱신_실패(self):
        response = self.client.post(self.url, {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
