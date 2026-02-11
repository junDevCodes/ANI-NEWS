"""accounts 모델 단위 테스트"""

from datetime import timedelta

from django.db import IntegrityError
from django.test import TestCase
from django.utils import timezone

from accounts.factories import AdminUserFactory, PasswordHistoryFactory, UserFactory
from accounts.models import PasswordHistory, User


class UserModelTest(TestCase):
    """User 모델 기본 동작 검증"""

    def test_이메일로_사용자_생성(self):
        """이메일 기반 사용자 생성이 정상 동작한다"""
        user = UserFactory(email="test@example.com")
        self.assertEqual(user.email, "test@example.com")
        self.assertTrue(user.is_active)
        self.assertFalse(user.is_staff)
        self.assertIsNotNone(user.pk)

    def test_이메일_유니크_제약조건(self):
        """동일 이메일로 중복 생성 시 IntegrityError가 발생한다"""
        UserFactory(email="dup@test.com")
        with self.assertRaises(IntegrityError):
            User.objects.create_user(
                email="dup@test.com",
                username="dup2",
                password="Test1234!",
            )

    def test_USERNAME_FIELD가_email이다(self):
        """User 모델의 USERNAME_FIELD가 email로 설정되어 있다"""
        self.assertEqual(User.USERNAME_FIELD, "email")

    def test_관리자_생성(self):
        """AdminUserFactory로 관리자 사용자를 생성한다"""
        admin = AdminUserFactory()
        self.assertTrue(admin.is_staff)
        self.assertTrue(admin.is_superuser)

    def test_패스워드_검증(self):
        """set_password로 설정된 패스워드가 check_password로 검증된다"""
        user = UserFactory()
        self.assertTrue(user.check_password("Test1234!"))
        self.assertFalse(user.check_password("wrong"))

    def test_기본_failed_login_count(self):
        """신규 사용자의 failed_login_count 기본값은 0이다"""
        user = UserFactory()
        self.assertEqual(user.failed_login_count, 0)

    def test_기본_locked_until이_None(self):
        """신규 사용자의 locked_until 기본값은 None이다"""
        user = UserFactory()
        self.assertIsNone(user.locked_until)


class UserRoleTest(TestCase):
    """User.role 필드 동작 검증"""

    def test_기본_역할은_user(self):
        """신규 사용자의 기본 role은 'user'이다"""
        user = UserFactory()
        self.assertEqual(user.role, 'user')

    def test_admin_역할_설정(self):
        """role='admin'으로 생성하면 is_staff가 True이다"""
        admin = AdminUserFactory()
        self.assertEqual(admin.role, 'admin')
        self.assertTrue(admin.is_staff)

    def test_is_staff_동기화_admin(self):
        """role을 'admin'으로 변경하면 is_staff가 True가 된다"""
        user = UserFactory()
        user.role = 'admin'
        user.save()
        user.refresh_from_db()
        self.assertTrue(user.is_staff)

    def test_is_staff_동기화_user(self):
        """role을 'user'로 변경하면 is_staff가 False가 된다"""
        admin = AdminUserFactory(is_superuser=False)
        admin.role = 'user'
        admin.save()
        admin.refresh_from_db()
        self.assertFalse(admin.is_staff)

    def test_superuser는_항상_admin(self):
        """is_superuser=True이면 role이 자동으로 'admin'이 된다"""
        user = User.objects.create_user(
            email='super@test.com',
            username='super',
            password='Test1234!',
            is_superuser=True,
        )
        self.assertEqual(user.role, 'admin')
        self.assertTrue(user.is_staff)

    def test_is_admin_property(self):
        """is_admin 프로퍼티가 role='admin'일 때 True를 반환한다"""
        admin = AdminUserFactory()
        user = UserFactory()
        self.assertTrue(admin.is_admin)
        self.assertFalse(user.is_admin)

    def test_역할_변경_후_동기화(self):
        """user → admin → user 역할 전환이 is_staff와 동기화된다"""
        user = UserFactory()
        self.assertFalse(user.is_staff)

        user.role = 'admin'
        user.save()
        user.refresh_from_db()
        self.assertTrue(user.is_staff)

        user.role = 'user'
        user.save()
        user.refresh_from_db()
        self.assertFalse(user.is_staff)


class AccountLockTest(TestCase):
    """계정 잠금 관련 모델 동작 검증"""

    def test_잠금_시간_설정(self):
        """locked_until을 설정하면 계정이 잠금 상태가 된다"""
        user = UserFactory()
        lock_time = timezone.now() + timedelta(minutes=5)
        user.locked_until = lock_time
        user.save(update_fields=["locked_until"])

        user.refresh_from_db()
        self.assertIsNotNone(user.locked_until)

    def test_로그인_실패_카운트_증가(self):
        """failed_login_count를 직접 증가시킬 수 있다"""
        user = UserFactory()
        user.failed_login_count = 3
        user.save(update_fields=["failed_login_count"])

        user.refresh_from_db()
        self.assertEqual(user.failed_login_count, 3)

    def test_잠금_해제_초기화(self):
        """잠금 해제 시 failed_login_count와 locked_until을 초기화한다"""
        user = UserFactory()
        user.failed_login_count = 5
        user.locked_until = timezone.now() + timedelta(minutes=5)
        user.save(update_fields=["failed_login_count", "locked_until"])

        # 잠금 해제
        user.failed_login_count = 0
        user.locked_until = None
        user.save(update_fields=["failed_login_count", "locked_until"])

        user.refresh_from_db()
        self.assertEqual(user.failed_login_count, 0)
        self.assertIsNone(user.locked_until)


class PasswordHistoryTest(TestCase):
    """PasswordHistory 모델 검증"""

    def test_비밀번호_이력_생성(self):
        """비밀번호 이력을 생성한다"""
        history = PasswordHistoryFactory()
        self.assertIsNotNone(history.pk)
        self.assertIsNotNone(history.password_hash)
        self.assertIsNotNone(history.user)

    def test_사용자_삭제시_이력_연쇄_삭제(self):
        """사용자 삭제 시 비밀번호 이력도 함께 삭제된다"""
        history = PasswordHistoryFactory()
        user_id = history.user.id
        history.user.delete()
        self.assertFalse(PasswordHistory.objects.filter(user_id=user_id).exists())

    def test_이력_복수건_생성(self):
        """동일 사용자에 대해 여러 비밀번호 이력을 생성할 수 있다"""
        user = UserFactory()
        PasswordHistoryFactory(user=user, password_hash="hash1")
        PasswordHistoryFactory(user=user, password_hash="hash2")

        histories = PasswordHistory.objects.filter(user=user)
        self.assertEqual(histories.count(), 2)
        hashes = set(histories.values_list("password_hash", flat=True))
        self.assertEqual(hashes, {"hash1", "hash2"})
