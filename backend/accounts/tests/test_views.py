"""accounts 인증 API 테스트"""

from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.factories import UserFactory
from accounts.models import PendingRegistration, User


class RegisterViewTest(TestCase):
    """POST /api/v1/auth/register 테스트 (이메일 인증 2단계)"""

    def setUp(self):
        self.client = APIClient()
        self.register_url = reverse("accounts:auth-register")
        self.verify_url = reverse("accounts:auth-verify-email")
        self.valid_data = {
            "email": "new@test.com",
            "password": "Test1234!",
            "password_confirm": "Test1234!",
            "nickname": "신규유저",
        }

    def test_1단계_인증코드_발송_성공(self):
        """회원가입 1단계: PendingRegistration 생성 확인"""
        response = self.client.post(self.register_url, self.valid_data, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        # User는 아직 생성되지 않음
        self.assertFalse(User.objects.filter(email="new@test.com").exists())
        # PendingRegistration이 생성됨
        self.assertTrue(PendingRegistration.objects.filter(email="new@test.com").exists())

    def test_2단계_인증코드_확인_후_회원가입_완료(self):
        """회원가입 2단계: 인증 코드 확인 → User 생성"""
        # 1단계 실행
        self.client.post(self.register_url, self.valid_data, format="json")
        pending = PendingRegistration.objects.get(email="new@test.com")

        # 2단계: 인증 코드 확인
        response = self.client.post(
            self.verify_url,
            {"email": "new@test.com", "code": pending.verification_code},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(User.objects.filter(email="new@test.com").exists())
        # PendingRegistration 삭제 확인
        self.assertFalse(PendingRegistration.objects.filter(email="new@test.com").exists())

    def test_잘못된_인증코드_실패(self):
        """잘못된 인증 코드로 2단계 실패"""
        self.client.post(self.register_url, self.valid_data, format="json")
        response = self.client.post(
            self.verify_url,
            {"email": "new@test.com", "code": "000000"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_만료된_인증코드_실패(self):
        """만료된 인증 코드로 2단계 실패"""
        self.client.post(self.register_url, self.valid_data, format="json")
        pending = PendingRegistration.objects.get(email="new@test.com")
        # 만료 시간을 과거로 설정
        pending.expires_at = timezone.now() - timedelta(minutes=1)
        pending.save(update_fields=["expires_at"])

        response = self.client.post(
            self.verify_url,
            {"email": "new@test.com", "code": pending.verification_code},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_중복_이메일_회원가입_실패(self):
        UserFactory(email="new@test.com")
        response = self.client.post(self.register_url, self.valid_data, format="json")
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

    def test_로그인_응답에_role_포함(self):
        """로그인 성공 시 응답에 role 필드가 포함된다"""
        response = self.client.post(
            self.url,
            {"email": "login@test.com", "password": "Test1234!"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        user_data = response.json()["data"]["user"]
        self.assertIn("role", user_data)
        self.assertEqual(user_data["role"], "user")

    def test_admin_로그인_응답에_admin_role(self):
        """관리자 로그인 시 role='admin'이 응답에 포함된다"""
        from accounts.factories import AdminUserFactory
        admin = AdminUserFactory(email="admin_login@test.com")
        admin.set_password("Test1234!")
        admin.save()

        response = self.client.post(
            self.url,
            {"email": "admin_login@test.com", "password": "Test1234!"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        user_data = response.json()["data"]["user"]
        self.assertEqual(user_data["role"], "admin")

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
