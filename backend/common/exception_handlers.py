"""
DRF 전역 예외 핸들러

06_ERROR_HANDLING.md §3에 정의된 예외 처리 체계를 구현합니다.
모든 예외를 표준 에러 응답 형식으로 변환하여 반환합니다.

설정 방법 (config/settings/base.py):
    REST_FRAMEWORK = {
        'EXCEPTION_HANDLER': 'common.exception_handlers.custom_exception_handler',
    }
"""

import logging
import traceback

from django.core.exceptions import PermissionDenied
from django.utils import timezone as tz
from django.http import Http404
from rest_framework import status
from rest_framework.exceptions import (
    APIException,
    AuthenticationFailed,
    NotAuthenticated,
    PermissionDenied as DRFPermissionDenied,
    ValidationError,
)
from rest_framework.response import Response
from rest_framework.views import exception_handler

from common.exceptions import BaseCustomException

logger = logging.getLogger('django.request')


def custom_exception_handler(exc, context):
    """
    전역 예외 핸들러

    모든 예외를 가로채서 표준화된 에러 응답 형식으로 변환합니다.
    처리 우선순위:
        1. BaseCustomException (커스텀 예외)
        2. DRF ValidationError (유효성 검증 오류)
        3. DRF AuthenticationFailed / NotAuthenticated (인증 오류)
        4. DRF PermissionDenied (권한 오류)
        5. Django Http404 (리소스 없음)
        6. Django PermissionDenied (접근 거부)
        7. 기타 DRF APIException
        8. 처리되지 않은 예외 (500)

    Args:
        exc: 발생한 예외 객체
        context: 뷰, 요청 등 컨텍스트 정보를 담은 딕셔너리

    Returns:
        Response: 표준 에러 응답
    """
    # 요청에서 request_id 추출 (RequestIdMiddleware에서 주입)
    request = context.get('request')
    request_id = getattr(request, 'request_id', None)
    if not request_id:
        request_id = f"req_{tz.now().strftime('%Y%m%d%H%M%S%f')}"

    # DRF 기본 핸들러 호출 (기본 처리 결과 참조용)
    response = exception_handler(exc, context)

    # --------------------------------------------------------
    # 1. 커스텀 예외 처리
    # --------------------------------------------------------
    if isinstance(exc, BaseCustomException):
        error_response = build_error_response(
            code=exc.code,
            message=str(exc.detail),
            details=exc.extra_data.get('errors', []),
            request_id=request_id,
        )
        response = Response(error_response, status=exc.status_code)
        log_exception(exc, context, request_id, level='warning')

    # --------------------------------------------------------
    # 2. DRF 유효성 검증 오류
    # --------------------------------------------------------
    elif isinstance(exc, ValidationError):
        error_response = build_error_response(
            code='VALIDATION_ERROR',
            message='입력값이 유효하지 않습니다.',
            details=format_validation_errors(exc.detail),
            request_id=request_id,
        )
        response = Response(error_response, status=status.HTTP_400_BAD_REQUEST)
        log_exception(exc, context, request_id, level='warning')

    # --------------------------------------------------------
    # 3. DRF 인증 오류
    # --------------------------------------------------------
    elif isinstance(exc, (AuthenticationFailed, NotAuthenticated)):
        error_response = build_error_response(
            code='AUTH_REQUIRED',
            message='인증이 필요합니다.',
            request_id=request_id,
        )
        response = Response(error_response, status=status.HTTP_401_UNAUTHORIZED)

    # --------------------------------------------------------
    # 4. DRF 권한 오류
    # --------------------------------------------------------
    elif isinstance(exc, DRFPermissionDenied):
        error_response = build_error_response(
            code='AUTH_PERMISSION_DENIED',
            message='해당 작업을 수행할 권한이 없습니다.',
            request_id=request_id,
        )
        response = Response(error_response, status=status.HTTP_403_FORBIDDEN)

    # --------------------------------------------------------
    # 5. Django Http404
    # --------------------------------------------------------
    elif isinstance(exc, Http404):
        error_response = build_error_response(
            code='RESOURCE_NOT_FOUND',
            message='요청한 리소스를 찾을 수 없습니다.',
            request_id=request_id,
        )
        response = Response(error_response, status=status.HTTP_404_NOT_FOUND)

    # --------------------------------------------------------
    # 6. Django PermissionDenied
    # --------------------------------------------------------
    elif isinstance(exc, PermissionDenied):
        error_response = build_error_response(
            code='AUTH_PERMISSION_DENIED',
            message='접근이 거부되었습니다.',
            request_id=request_id,
        )
        response = Response(error_response, status=status.HTTP_403_FORBIDDEN)

    # --------------------------------------------------------
    # 7. 기타 DRF APIException
    # --------------------------------------------------------
    elif isinstance(exc, APIException):
        error_response = build_error_response(
            code=getattr(exc, 'default_code', 'API_ERROR'),
            message=str(exc.detail),
            request_id=request_id,
        )
        response = Response(error_response, status=exc.status_code)
        log_exception(exc, context, request_id, level='warning')

    # --------------------------------------------------------
    # 8. 처리되지 않은 예외 (500 Internal Server Error)
    # --------------------------------------------------------
    elif response is None:
        error_response = build_error_response(
            code='SYSTEM_INTERNAL_ERROR',
            message='서버 오류가 발생했습니다.',
            request_id=request_id,
        )
        response = Response(
            error_response,
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )
        log_exception(
            exc, context, request_id,
            level='error',
            include_traceback=True,
        )

    # 응답 헤더에 X-Request-ID 추가 (요청 추적용)
    if response:
        response['X-Request-ID'] = request_id

    return response


def build_error_response(code, message, details=None, request_id=None):
    """
    표준화된 에러 응답 딕셔너리를 생성합니다.

    Args:
        code: 에러 코드 (예: "VALIDATION_ERROR", "AUTH_REQUIRED")
        message: 사용자 친화적 에러 메시지
        details: 에러 상세 정보 리스트 (선택적)
        request_id: 요청 고유 ID

    Returns:
        dict: 표준 에러 응답 형식의 딕셔너리
    """
    response = {
        'success': False,
        'error': {
            'code': code,
            'message': message,
        },
        'meta': {
            'request_id': request_id,
            'timestamp': tz.now().isoformat(),
        },
    }

    # 상세 정보가 있으면 추가
    if details:
        response['error']['details'] = details

    return response


def format_validation_errors(errors):
    """
    DRF 유효성 검증 오류를 표준 에러 상세 형식으로 변환합니다.

    DRF의 유효성 검증 오류는 다양한 형식으로 올 수 있습니다:
        - dict: 필드별 오류 (예: {"email": ["이미 존재합니다."]})
        - list: 비필드 오류 (예: ["비밀번호가 일치하지 않습니다."])
        - str: 단일 오류 메시지

    Args:
        errors: DRF ValidationError.detail (dict, list, 또는 str)

    Returns:
        list: 표준화된 에러 상세 정보 리스트
              [{"field": "email", "code": "VALIDATION_ERROR", "message": "..."}]
    """
    formatted = []

    if isinstance(errors, dict):
        # 필드별 유효성 검증 오류
        for field, messages in errors.items():
            if isinstance(messages, list):
                for msg in messages:
                    formatted.append({
                        'field': field,
                        'code': 'VALIDATION_ERROR',
                        'message': str(msg),
                    })
            else:
                formatted.append({
                    'field': field,
                    'code': 'VALIDATION_ERROR',
                    'message': str(messages),
                })
    elif isinstance(errors, list):
        # 비필드 오류 리스트
        for error in errors:
            formatted.append({
                'field': None,
                'code': 'VALIDATION_ERROR',
                'message': str(error),
            })
    else:
        # 단일 문자열 오류
        formatted.append({
            'field': None,
            'code': 'VALIDATION_ERROR',
            'message': str(errors),
        })

    return formatted


def log_exception(exc, context, request_id, level='error', include_traceback=False):
    """
    예외 정보를 로깅합니다.

    요청 경로, HTTP 메서드, 사용자, 뷰 등 컨텍스트 정보와 함께
    예외를 로깅합니다. 500 에러의 경우 트레이스백을 포함합니다.

    Args:
        exc: 발생한 예외 객체
        context: 뷰, 요청 등 컨텍스트 정보
        request_id: 요청 고유 ID
        level: 로그 레벨 ("error", "warning", "info")
        include_traceback: 트레이스백 포함 여부
    """
    request = context.get('request')
    view = context.get('view')

    log_data = {
        'request_id': request_id,
        'exception_type': type(exc).__name__,
        'exception_message': str(exc),
        'path': request.path if request else None,
        'method': request.method if request else None,
        'user': str(request.user) if request and hasattr(request, 'user') else None,
        'view': view.__class__.__name__ if view else None,
    }

    log_message = f"[{request_id}] {type(exc).__name__}: {str(exc)}"

    # 심각한 오류의 경우 트레이스백 포함
    if include_traceback:
        log_data['traceback'] = traceback.format_exc()
        log_message += f"\n{traceback.format_exc()}"

    # 로그 레벨에 따라 출력
    if level == 'error':
        logger.error(log_message, extra=log_data)
    elif level == 'warning':
        logger.warning(log_message, extra=log_data)
    else:
        logger.info(log_message, extra=log_data)
