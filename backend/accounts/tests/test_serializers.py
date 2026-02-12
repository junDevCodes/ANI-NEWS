"""accounts 시리얼라이저 단위 테스트"""

from django.test import TestCase

from accounts.factories import AdminUserFactory, UserFactory
from accounts.serializers import (
    CustomTokenObtainPairSerializer,
    RegisterSerializer,
    UserResponseSerializer,
)


class RegisterSerializerTest(TestCase):
    """RegisterSerializer 유효성 검증 테스트"""

    def _valid_data(self, **overrides):
        """유효한 회원가입 데이터를 반환한다"""
        data = {
            "email": "new@test.com",
            "password": "Test1234!",
            "password_confirm": "Test1234!",
            "nickname": "테스트유저",
        }
        data.update(overrides)
        return data

    def test_유효한_데이터로_검증_통과(self):
        """모든 필드가 유효하면 검증을 통과한다"""
        serializer = RegisterSerializer(data=self._valid_data())
        self.assertTrue(serializer.is_valid())

    def test_중복_이메일_거부(self):
        """이미 존재하는 이메일은 거부한다"""
        UserFactory(email="dup@test.com")
        serializer = RegisterSerializer(
            data=self._valid_data(email="dup@test.com")
        )
        self.assertFalse(serializer.is_valid())
        self.assertIn("email", serializer.errors)

    def test_이메일_대소문자_무시_중복_검사(self):
        """이메일 중복 검사는 대소문자를 구분하지 않는다"""
        UserFactory(email="test@test.com")
        serializer = RegisterSerializer(
            data=self._valid_data(email="TEST@TEST.COM")
        )
        self.assertFalse(serializer.is_valid())
        self.assertIn("email", serializer.errors)

    def test_비밀번호_대문자_누락_거부(self):
        """대문자가 없는 비밀번호는 거부한다"""
        serializer = RegisterSerializer(
            data=self._valid_data(
                password="test1234!",
                password_confirm="test1234!",
            )
        )
        self.assertFalse(serializer.is_valid())
        self.assertIn("password", serializer.errors)

    def test_비밀번호_소문자_누락_거부(self):
        """소문자가 없는 비밀번호는 거부한다"""
        serializer = RegisterSerializer(
            data=self._valid_data(
                password="TEST1234!",
                password_confirm="TEST1234!",
            )
        )
        self.assertFalse(serializer.is_valid())
        self.assertIn("password", serializer.errors)

    def test_비밀번호_숫자_누락_거부(self):
        """숫자가 없는 비밀번호는 거부한다"""
        serializer = RegisterSerializer(
            data=self._valid_data(
                password="TestTest!",
                password_confirm="TestTest!",
            )
        )
        self.assertFalse(serializer.is_valid())
        self.assertIn("password", serializer.errors)

    def test_비밀번호_특수문자_누락_거부(self):
        """특수문자가 없는 비밀번호는 거부한다"""
        serializer = RegisterSerializer(
            data=self._valid_data(
                password="Test1234x",
                password_confirm="Test1234x",
            )
        )
        self.assertFalse(serializer.is_valid())
        self.assertIn("password", serializer.errors)

    def test_비밀번호_불일치_거부(self):
        """password와 password_confirm이 다르면 거부한다"""
        serializer = RegisterSerializer(
            data=self._valid_data(password_confirm="Different1!")
        )
        self.assertFalse(serializer.is_valid())
        self.assertIn("password_confirm", serializer.errors)

    def test_닉네임_특수문자_거부(self):
        """닉네임에 특수문자가 포함되면 거부한다"""
        serializer = RegisterSerializer(
            data=self._valid_data(nickname="test@user")
        )
        self.assertFalse(serializer.is_valid())
        self.assertIn("nickname", serializer.errors)

    def test_닉네임_한국어_허용(self):
        """닉네임에 한국어를 허용한다"""
        serializer = RegisterSerializer(
            data=self._valid_data(nickname="홍길동")
        )
        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_사용자_생성_성공(self):
        """유효한 데이터로 사용자를 생성한다"""
        serializer = RegisterSerializer(data=self._valid_data())
        self.assertTrue(serializer.is_valid())
        user = serializer.save()
        self.assertEqual(user.email, "new@test.com")
        self.assertTrue(user.check_password("Test1234!"))


class UserResponseSerializerTest(TestCase):
    """UserResponseSerializer 출력 필드 검증"""

    def test_응답_필드_포함(self):
        """id, email, nickname, date_joined 필드가 응답에 포함된다"""
        user = UserFactory()
        serializer = UserResponseSerializer(user)
        data = serializer.data
        self.assertIn("id", data)
        self.assertIn("email", data)
        self.assertIn("nickname", data)
        self.assertIn("date_joined", data)

    def test_패스워드_필드_미포함(self):
        """응답에 password 필드가 포함되지 않는다"""
        user = UserFactory()
        serializer = UserResponseSerializer(user)
        self.assertNotIn("password", serializer.data)

    def test_role_필드_포함(self):
        """응답에 role 필드가 포함된다"""
        user = UserFactory()
        serializer = UserResponseSerializer(user)
        self.assertIn("role", serializer.data)
        self.assertEqual(serializer.data["role"], "user")

    def test_admin_role_직렬화(self):
        """관리자의 role이 'admin'으로 직렬화된다"""
        admin = AdminUserFactory()
        serializer = UserResponseSerializer(admin)
        self.assertEqual(serializer.data["role"], "admin")


class CustomTokenObtainPairSerializerTest(TestCase):
    """JWT 토큰 클레임 검증"""

    def test_토큰에_role_클레임_포함(self):
        """JWT 토큰에 role 클레임이 포함된다"""
        user = UserFactory()
        token = CustomTokenObtainPairSerializer.get_token(user)
        self.assertEqual(token['role'], 'user')

    def test_admin_토큰_role_클레임(self):
        """관리자 JWT 토큰에 role='admin' 클레임이 포함된다"""
        admin = AdminUserFactory()
        token = CustomTokenObtainPairSerializer.get_token(admin)
        self.assertEqual(token['role'], 'admin')
