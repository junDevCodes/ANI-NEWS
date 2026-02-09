"""감사 로깅 미들웨어

요청 컨텍스트(사용자, IP, User-Agent)를 스레드 로컬에 저장하여
DB 트리거에서 참조할 수 있도록 한다.

또한 애플리케이션 레벨에서 AuditLog를 생성하는 유틸리티를 제공한다.
"""

import threading

from django.utils.deprecation import MiddlewareMixin

# 스레드 로컬 저장소 — 현재 요청의 사용자/IP 정보
_audit_context = threading.local()


def get_audit_user():
    """현재 요청의 인증된 사용자를 반환한다."""
    return getattr(_audit_context, "user", None)


def get_audit_ip():
    """현재 요청의 클라이언트 IP를 반환한다."""
    return getattr(_audit_context, "ip_address", None)


def get_audit_user_agent():
    """현재 요청의 User-Agent를 반환한다."""
    return getattr(_audit_context, "user_agent", "")


class AuditMiddleware(MiddlewareMixin):
    """감사 로깅을 위한 요청 컨텍스트 저장 미들웨어.

    뷰 처리 전에 사용자, IP, User-Agent를 스레드 로컬에 저장하고,
    응답 후에 정리한다.
    """

    def process_request(self, request):
        """요청 컨텍스트를 스레드 로컬에 저장한다."""
        _audit_context.user = (
            request.user if hasattr(request, "user") and request.user.is_authenticated
            else None
        )
        _audit_context.ip_address = self._get_client_ip(request)
        _audit_context.user_agent = request.META.get("HTTP_USER_AGENT", "")[:500]

    def process_response(self, request, response):
        """스레드 로컬을 정리한다."""
        _audit_context.user = None
        _audit_context.ip_address = None
        _audit_context.user_agent = ""
        return response

    @staticmethod
    def _get_client_ip(request) -> str:
        """프록시를 고려하여 클라이언트 IP를 추출한다."""
        x_forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
        if x_forwarded_for:
            return x_forwarded_for.split(",")[0].strip()
        return request.META.get("REMOTE_ADDR", "")


def create_audit_log(table_name, record_id, action, old_data=None, new_data=None):
    """애플리케이션 레벨에서 감사 로그를 생성한다.

    DB 트리거가 아닌 Django 코드에서 직접 감사 로그를 남겨야 할 때 사용한다.

    Args:
        table_name: 변경된 테이블명
        record_id: 변경된 레코드 ID
        action: 작업 유형 (INSERT/UPDATE/DELETE)
        old_data: 변경 전 데이터 (딕셔너리)
        new_data: 변경 후 데이터 (딕셔너리)
    """
    from common.models import AuditLog

    AuditLog.objects.create(
        table_name=table_name,
        record_id=record_id,
        action=action,
        old_data=old_data,
        new_data=new_data,
        user=get_audit_user(),
        ip_address=get_audit_ip() or None,
        user_agent=get_audit_user_agent(),
    )
