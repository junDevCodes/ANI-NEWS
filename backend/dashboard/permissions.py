"""관리자 권한 클래스

is_authenticated + is_staff 조건을 검증한다.
"""

from rest_framework.permissions import BasePermission


class IsAdminStaff(BasePermission):
    """관리자(staff) 권한 클래스

    인증된 사용자이면서 is_staff=True인 경우만 접근을 허용한다.
    accounts.User 모델에서 role='admin'이면 is_staff=True로 자동 동기화된다.
    """

    message = "관리자 권한이 필요합니다."

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.is_staff
        )
