"""create_admin 관리 커맨드 테스트"""

from io import StringIO

from django.core.management import call_command
from django.test import TestCase

from accounts.factories import UserFactory
from accounts.models import User


class CreateAdminCommandTest(TestCase):
    """create_admin 커맨드 동작 검증"""

    def test_기본_관리자_생성(self):
        """기본 옵션으로 관리자 계정을 생성한다"""
        out = StringIO()
        call_command('create_admin', stdout=out)

        user = User.objects.get(email='admin@aninews.kr')
        self.assertEqual(user.role, 'admin')
        self.assertTrue(user.is_staff)
        self.assertEqual(user.nickname, '관리자')
        self.assertTrue(user.check_password('Admin1234!'))
        self.assertIn('생성 완료', out.getvalue())

    def test_기존_계정_관리자_승격(self):
        """--update 옵션으로 기존 계정을 관리자로 승격한다"""
        user = UserFactory(email='existing@test.com')
        self.assertEqual(user.role, 'user')

        out = StringIO()
        call_command(
            'create_admin',
            email='existing@test.com',
            update=True,
            stdout=out,
        )

        user.refresh_from_db()
        self.assertEqual(user.role, 'admin')
        self.assertTrue(user.is_staff)
        self.assertIn('승격', out.getvalue())

    def test_dry_run_모드(self):
        """--dry-run 옵션으로 실제 생성 없이 시뮬레이션한다"""
        out = StringIO()
        call_command('create_admin', dry_run=True, stdout=out)

        self.assertFalse(User.objects.filter(email='admin@aninews.kr').exists())
        self.assertIn('DRY-RUN', out.getvalue())
