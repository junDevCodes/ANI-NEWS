"""사용자 프로필 및 비밀번호 변경 API 테스트"""

from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from accounts.factories import UserFactory
from accounts.models import PasswordHistory


class UserProfileViewGetTest(TestCase):
    """GET /api/v1/auth/user 프로필 조회 테스트"""

    def setUp(self):
        self.client = APIClient()
        self.url = reverse("accounts:auth-user")
        self.user = UserFactory(email="profile@test.com", nickname="프로필유저")

    def test_미인증_프로필_조회_실패(self):
        """인증되지 않은 사용자가 프로필 조회하면 401을 반환한다"""
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_프로필_조회_성공(self):
        """인증된 사용자가 프로필을 조회하면 200과 사용자 정보를 반환한다"""
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()["data"]
        self.assertEqual(data["email"], "profile@test.com")
        self.assertEqual(data["nickname"], "프로필유저")

    def test_프로필_조회에_role_포함(self):
        """프로필 조회 응답에 role 필드가 포함된다"""
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()["data"]
        self.assertIn("role", data)
        self.assertEqual(data["role"], "user")


class UserProfileViewPatchTest(TestCase):
    """PATCH /api/v1/auth/user 닉네임 수정 테스트"""

    def setUp(self):
        self.client = APIClient()
        self.url = reverse("accounts:auth-user")
        self.user = UserFactory(email="edit@test.com", nickname="원래닉네임")
        self.client.force_authenticate(user=self.user)

    def test_닉네임_수정_성공(self):
        """유효한 닉네임으로 수정하면 200을 반환한다"""
        response = self.client.patch(
            self.url, {"nickname": "새닉네임"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        self.assertEqual(self.user.nickname, "새닉네임")

    def test_중복_닉네임_수정_실패(self):
        """이미 사용 중인 닉네임으로 수정하면 400을 반환한다"""
        UserFactory(nickname="점유됨")
        response = self.client.patch(
            self.url, {"nickname": "점유됨"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_유효하지_않은_닉네임_수정_실패(self):
        """특수문자가 포함된 닉네임으로 수정하면 400을 반환한다"""
        response = self.client.patch(
            self.url, {"nickname": "bad!name"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_자기_닉네임_그대로_수정_성공(self):
        """현재 자신의 닉네임을 다시 설정하면 성공한다"""
        response = self.client.patch(
            self.url, {"nickname": "원래닉네임"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)


class PasswordChangeViewTest(TestCase):
    """POST /api/v1/auth/password/change 비밀번호 변경 테스트"""

    def setUp(self):
        self.client = APIClient()
        self.url = reverse("accounts:auth-password-change")
        self.user = UserFactory(email="pw@test.com")
        self.client.force_authenticate(user=self.user)
        self.valid_data = {
            "current_password": "Test1234!",
            "new_password": "NewPass1!",
            "new_password_confirm": "NewPass1!",
        }

    def test_미인증_비밀번호_변경_실패(self):
        """인증되지 않은 사용자가 비밀번호 변경하면 401을 반환한다"""
        self.client.force_authenticate(user=None)
        response = self.client.post(self.url, self.valid_data, format="json")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_비밀번호_변경_성공(self):
        """올바른 현재 비밀번호와 유효한 새 비밀번호로 변경하면 200을 반환한다"""
        response = self.client.post(self.url, self.valid_data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # 새 비밀번호로 로그인 가능한지 확인
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("NewPass1!"))

    def test_비밀번호_변경_시_이력_기록(self):
        """비밀번호 변경 후 PasswordHistory에 이력이 남는다"""
        self.client.post(self.url, self.valid_data, format="json")
        self.assertEqual(
            PasswordHistory.objects.filter(user=self.user).count(), 1
        )

    def test_잘못된_현재_비밀번호_변경_실패(self):
        """현재 비밀번호가 틀리면 401을 반환한다"""
        data = {**self.valid_data, "current_password": "Wrong1234!"}
        response = self.client.post(self.url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_약한_새_비밀번호_변경_실패(self):
        """약한 새 비밀번호로 변경하면 400을 반환한다"""
        data = {
            **self.valid_data,
            "new_password": "weak",
            "new_password_confirm": "weak",
        }
        response = self.client.post(self.url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_새_비밀번호_불일치_변경_실패(self):
        """새 비밀번호와 확인이 일치하지 않으면 400을 반환한다"""
        data = {**self.valid_data, "new_password_confirm": "Different1!"}
        response = self.client.post(self.url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
