"""
Request ID 미들웨어

모든 요청에 고유한 요청 ID를 부여합니다.
클라이언트에서 X-Request-ID 헤더를 보내면 해당 값을 사용하고,
없으면 새로운 UUID 기반 ID를 생성합니다.

설정 방법 (config/settings/base.py):
    MIDDLEWARE = [
        ...
        'common.middleware.request_id.RequestIdMiddleware',
    ]
"""

import uuid
import re


class RequestIdMiddleware:
    """
    Request ID 추가 미들웨어

    기능:
        1. 요청 헤더에서 X-Request-ID를 확인
        2. 없으면 UUID 기반 고유 ID 생성 (형식: req_<16자리 hex>)
        3. request.request_id에 저장 (뷰, 예외 핸들러 등에서 사용)
        4. 응답 헤더에 X-Request-ID 추가 (클라이언트 추적용)
    """

    def __init__(self, get_response):
        """
        미들웨어 초기화

        Args:
            get_response: 다음 미들웨어 또는 뷰를 호출하는 콜러블
        """
        self.get_response = get_response

    def __call__(self, request):
        """
        요청/응답 처리

        Args:
            request: Django HttpRequest 객체

        Returns:
            HttpResponse: X-Request-ID 헤더가 추가된 응답
        """
        # 요청 헤더에서 X-Request-ID 추출, 없으면 새로 생성
        request_id = request.headers.get('X-Request-ID')
        if request_id:
            # 로그 주입 방지: 영숫자, -, _ 만 허용하고 길이 제한
            request_id = request_id.strip()[:64]
            request_id = re.sub(r'[^a-zA-Z0-9_-]', '', request_id)
        if not request_id:
            request_id = f"req_{uuid.uuid4().hex[:16]}"

        # 요청 객체에 request_id 속성 추가
        request.request_id = request_id

        # 다음 미들웨어/뷰 호출
        response = self.get_response(request)

        # 응답 헤더에 X-Request-ID 추가
        response['X-Request-ID'] = request_id

        return response
