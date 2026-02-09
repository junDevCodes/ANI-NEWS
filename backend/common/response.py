"""
공통 응답 래퍼 모듈

04_API_DTO_SPECIFICATION.md §3에 정의된 표준 응답 형식을 구현합니다.
모든 API 뷰에서 일관된 응답 구조를 사용하기 위한 헬퍼 함수를 제공합니다.
"""

from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response


def _build_meta(request_id=None):
    """
    응답 메타 정보를 생성하는 내부 헬퍼 함수

    Args:
        request_id: 요청 고유 ID (미들웨어에서 주입됨)

    Returns:
        dict: request_id와 timestamp를 포함하는 메타 딕셔너리
    """
    return {
        'request_id': request_id,
        'timestamp': timezone.now().isoformat(),
    }


def success_response(data, message=None, meta=None, status_code=200, request=None):
    """
    성공 응답을 생성합니다.

    표준 성공 응답 형식:
    {
        "success": true,
        "data": { ... },
        "message": "...",         # 선택적
        "meta": {
            "request_id": "...",
            "timestamp": "..."
        }
    }

    Args:
        data: 응답 데이터 (dict 또는 list)
        message: 성공 메시지 (선택적, 예: "회원가입이 완료되었습니다.")
        meta: 추가 메타 정보 (기본 메타에 병합됨)
        status_code: HTTP 상태 코드 (기본값: 200)
        request: DRF 요청 객체 (request_id 추출용)

    Returns:
        Response: DRF Response 객체
    """
    # 요청 객체에서 request_id 추출
    request_id = getattr(request, 'request_id', None) if request else None

    # 기본 메타 정보 생성
    response_meta = _build_meta(request_id=request_id)

    # 추가 메타 정보가 있으면 병합
    if meta:
        response_meta.update(meta)

    # 응답 본문 구성
    response_data = {
        'success': True,
        'data': data,
        'meta': response_meta,
    }

    # 메시지가 있으면 추가
    if message:
        response_data['message'] = message

    return Response(response_data, status=status_code)


def error_response(code, message, details=None, status_code=400, request=None):
    """
    에러 응답을 생성합니다.

    표준 에러 응답 형식:
    {
        "success": false,
        "error": {
            "code": "ERROR_CODE",
            "message": "에러 메시지",
            "details": [ ... ]     # 선택적
        },
        "meta": {
            "request_id": "...",
            "timestamp": "..."
        }
    }

    Args:
        code: 에러 코드 (예: "ARTICLE_NOT_FOUND", "VALIDATION_ERROR")
        message: 사용자 친화적 에러 메시지
        details: 에러 상세 정보 리스트 (필드별 유효성 검증 오류 등)
        status_code: HTTP 상태 코드 (기본값: 400)
        request: DRF 요청 객체 (request_id 추출용)

    Returns:
        Response: DRF Response 객체
    """
    # 요청 객체에서 request_id 추출
    request_id = getattr(request, 'request_id', None) if request else None

    # 에러 정보 구성
    error_data = {
        'code': code,
        'message': message,
    }

    # 상세 정보가 있으면 추가
    if details:
        error_data['details'] = details

    # 응답 본문 구성
    response_data = {
        'success': False,
        'error': error_data,
        'meta': _build_meta(request_id=request_id),
    }

    return Response(response_data, status=status_code)


def paginated_response(data, pagination, links=None, meta=None, request=None):
    """
    페이지네이션이 포함된 성공 응답을 생성합니다.

    표준 페이지네이션 응답 형식:
    {
        "success": true,
        "data": [ ... ],
        "pagination": {
            "type": "cursor" | "offset",
            ...
        },
        "_links": { ... },        # 선택적 (HATEOAS 링크)
        "meta": {
            "request_id": "...",
            "timestamp": "..."
        }
    }

    Args:
        data: 응답 데이터 리스트
        pagination: 페이지네이션 정보 딕셔너리
            - cursor 방식: type, next_cursor, prev_cursor, has_next, has_prev,
                           total_count, page_size
            - offset 방식: type, current_page, per_page, total_pages, total_count
        links: HATEOAS 링크 딕셔너리 (선택적)
        meta: 추가 메타 정보 (기본 메타에 병합됨)
        request: DRF 요청 객체 (request_id 추출용)

    Returns:
        Response: DRF Response 객체
    """
    # 요청 객체에서 request_id 추출
    request_id = getattr(request, 'request_id', None) if request else None

    # 기본 메타 정보 생성
    response_meta = _build_meta(request_id=request_id)

    # 추가 메타 정보가 있으면 병합
    if meta:
        response_meta.update(meta)

    # 응답 본문 구성
    response_data = {
        'success': True,
        'data': data,
        'pagination': pagination,
        'meta': response_meta,
    }

    # HATEOAS 링크가 있으면 추가
    if links:
        response_data['_links'] = links

    return Response(response_data, status=status.HTTP_200_OK)
