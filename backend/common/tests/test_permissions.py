"""Role 기반 Permission 클래스 테스트

IsAdminRole, IsUserOrAdmin 권한 검사를 단위 테스트한다.
"""

from unittest.mock import MagicMock

from django.test import TestCase

from accounts.factories import AdminUserFactory, UserFactory
from common.permissions import IsAdminRole, IsUserOrAdmin


class IsAdminRoleTest(TestCase):
    """IsAdminRole 권한 테스트"""

    def setUp(self):
        self.permission = IsAdminRole()
        self.view = MagicMock()

    def _make_request(self, user=None):
        """mock request 생성"""
        request = MagicMock()
        request.user = user
        return request

    def test_admin_역할_허용(self):
        """role='admin' 사용자는 접근이 허용된다"""
        admin = AdminUserFactory()
        request = self._make_request(user=admin)
        self.assertTrue(self.permission.has_permission(request, self.view))

    def test_user_역할_거부(self):
        """role='user' 사용자는 접근이 거부된다"""
        user = UserFactory()
        request = self._make_request(user=user)
        self.assertFalse(self.permission.has_permission(request, self.view))

    def test_미인증_사용자_거부(self):
        """미인증 사용자는 접근이 거부된다"""
        anon = MagicMock()
        anon.is_authenticated = False
        request = self._make_request(user=anon)
        self.assertFalse(self.permission.has_permission(request, self.view))


class IsUserOrAdminTest(TestCase):
    """IsUserOrAdmin 권한 테스트"""

    def setUp(self):
        self.permission = IsUserOrAdmin()
        self.view = MagicMock()

    def _make_request(self, user=None):
        """mock request 생성"""
        request = MagicMock()
        request.user = user
        return request

    def test_user_역할_허용(self):
        """role='user' 사용자는 접근이 허용된다"""
        user = UserFactory()
        request = self._make_request(user=user)
        self.assertTrue(self.permission.has_permission(request, self.view))

    def test_admin_역할_허용(self):
        """role='admin' 사용자는 접근이 허용된다"""
        admin = AdminUserFactory()
        request = self._make_request(user=admin)
        self.assertTrue(self.permission.has_permission(request, self.view))

    def test_미인증_사용자_거부(self):
        """미인증 사용자는 접근이 거부된다"""
        anon = MagicMock()
        anon.is_authenticated = False
        request = self._make_request(user=anon)
        self.assertFalse(self.permission.has_permission(request, self.view))
