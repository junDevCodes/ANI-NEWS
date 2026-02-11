"""Role 기반 접근 제어 Permission 클래스

User.role 필드를 기반으로 권한을 검사한다.
"""

from rest_framework.permissions import BasePermission


class IsAdminRole(BasePermission):
    """관리자(role='admin') 역할만 허용하는 권한"""

    message = '관리자 권한이 필요합니다.'

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and getattr(request.user, 'role', None) == 'admin'
        )


class IsUserOrAdmin(BasePermission):
    """인증된 일반 사용자(role='user') 또는 관리자(role='admin')만 허용하는 권한"""

    message = '로그인이 필요합니다.'

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        return getattr(request.user, 'role', None) in ('user', 'admin')
