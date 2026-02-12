"""
페이지네이션 유틸리티

04_API_DTO_SPECIFICATION.md §4에 정의된 페이지네이션 전략을 구현합니다.

1. CursorPagination: 커서 기반 페이지네이션 (뉴스 목록 등 실시간 데이터)
   - Base64 인코딩된 커서로 일관된 페이지 이동
   - 대용량 데이터셋에서 성능 우수
   - 데이터 삽입/삭제 시 중복/누락 방지

2. OffsetPagination: 오프셋 기반 페이지네이션 (검색 결과 등)
   - 전체 페이지 수 표시 필요 시 사용
   - 특정 페이지로 바로 이동 가능
"""

import base64
import json
import math
from datetime import datetime

from django.db import models


class CursorPagination:
    """
    커서 기반 페이지네이션

    커서는 id와 created_at을 Base64로 인코딩한 문자열입니다.
    클라이언트가 커서를 전달하면 해당 위치 이후의 데이터를 반환합니다.

    사용 예시:
        paginator = CursorPagination()
        results, pagination_info = paginator.paginate_queryset(
            queryset=Article.objects.all(),
            cursor=request.query_params.get('cursor'),
            limit=20,
        )
    """

    # 기본 페이지 크기
    DEFAULT_LIMIT = 20
    # 최소 페이지 크기
    MIN_LIMIT = 1
    # 최대 페이지 크기
    MAX_LIMIT = 100

    @staticmethod
    def encode_cursor(record_id, created_at):
        """
        커서를 Base64 문자열로 인코딩합니다.

        Args:
            record_id: 레코드의 ID (int)
            created_at: 레코드의 생성 시각 (datetime)

        Returns:
            str: Base64 인코딩된 커서 문자열
        """
        # datetime 객체를 ISO 형식 문자열로 변환
        if isinstance(created_at, datetime):
            created_at_str = created_at.isoformat()
        else:
            created_at_str = str(created_at)

        cursor_data = {
            'id': record_id,
            'created_at': created_at_str,
        }
        # JSON 직렬화 후 Base64 인코딩
        json_str = json.dumps(cursor_data, ensure_ascii=False)
        return base64.b64encode(json_str.encode('utf-8')).decode('utf-8')

    @staticmethod
    def decode_cursor(cursor_str):
        """
        Base64 커서 문자열을 디코딩합니다.

        Args:
            cursor_str: Base64 인코딩된 커서 문자열

        Returns:
            dict: {'id': int, 'created_at': str} 또는 유효하지 않으면 None

        Raises:
            ValueError: 커서 형식이 올바르지 않은 경우
        """
        if not cursor_str:
            return None

        try:
            # Base64 디코딩 후 JSON 파싱
            decoded_bytes = base64.b64decode(cursor_str)
            decoded_str = decoded_bytes.decode('utf-8')
            cursor_data = json.loads(decoded_str)

            # 필수 필드 존재 여부 확인
            if 'id' not in cursor_data or 'created_at' not in cursor_data:
                raise ValueError('커서에 필수 필드가 없습니다.')

            return cursor_data

        except (ValueError, json.JSONDecodeError, base64.binascii.Error) as e:
            raise ValueError(f'유효하지 않은 커서 형식입니다: {e}')

    def _validate_limit(self, limit):
        """
        페이지 크기 유효성 검증 및 보정

        Args:
            limit: 요청된 페이지 크기

        Returns:
            int: 유효한 범위 내로 보정된 페이지 크기
        """
        try:
            limit = int(limit)
        except (TypeError, ValueError):
            return self.DEFAULT_LIMIT

        return max(self.MIN_LIMIT, min(limit, self.MAX_LIMIT))

    def paginate_queryset(self, queryset, cursor=None, limit=None):
        """
        쿼리셋을 커서 기반으로 페이지네이션합니다.

        created_at 내림차순(최신순)으로 정렬된 데이터에서
        커서 위치 이후의 데이터를 limit 개수만큼 가져옵니다.

        Args:
            queryset: Django 쿼리셋 (created_at 필드 필요)
            cursor: Base64 인코딩된 커서 문자열 (None이면 첫 페이지)
            limit: 페이지 크기 (기본값: 20, 범위: 1-100)

        Returns:
            tuple: (results, pagination_info)
                - results: 페이지네이션된 레코드 리스트
                - pagination_info: 페이지네이션 메타 정보 딕셔너리
                    {
                        "type": "cursor",
                        "next_cursor": "...",
                        "prev_cursor": "...",
                        "has_next": true/false,
                        "has_prev": true/false,
                        "total_count": int,
                        "page_size": int,
                    }
        """
        limit = self._validate_limit(limit) if limit else self.DEFAULT_LIMIT

        # 전체 개수 조회
        total_count = queryset.count()

        # 커서가 있으면 해당 위치 이후 데이터 필터링
        has_prev = False
        if cursor:
            cursor_data = self.decode_cursor(cursor)
            if cursor_data:
                has_prev = True
                # created_at 내림차순 + id 내림차순 기준으로 커서 이후 데이터 조회
                queryset = queryset.filter(
                    models.Q(
                        created_at__lt=cursor_data['created_at']
                    ) | models.Q(
                        created_at=cursor_data['created_at'],
                        id__lt=cursor_data['id'],
                    )
                )

        # 최신순 정렬 후 limit + 1개 조회 (다음 페이지 존재 여부 확인용)
        queryset = queryset.order_by('-created_at', '-id')
        results = list(queryset[:limit + 1])

        # 다음 페이지 존재 여부 판단
        has_next = len(results) > limit
        if has_next:
            # limit + 1번째 항목은 결과에서 제외
            results = results[:limit]

        # 다음 커서 생성 (결과가 있고 다음 페이지가 있을 때)
        next_cursor = None
        if has_next and results:
            last_item = results[-1]
            next_cursor = self.encode_cursor(
                record_id=last_item.id,
                created_at=last_item.created_at,
            )

        # 이전 커서 (현재 페이지의 첫 번째 항목 기반)
        prev_cursor = None
        if has_prev and results:
            first_item = results[0]
            prev_cursor = self.encode_cursor(
                record_id=first_item.id,
                created_at=first_item.created_at,
            )

        # 페이지네이션 메타 정보
        pagination_info = {
            'type': 'cursor',
            'next_cursor': next_cursor,
            'prev_cursor': prev_cursor,
            'has_next': has_next,
            'has_prev': has_prev,
            'total_count': total_count,
            'page_size': limit,
        }

        return results, pagination_info


class OffsetPagination:
    """
    오프셋 기반 페이지네이션

    전통적인 page/per_page 방식의 페이지네이션입니다.
    검색 결과 등 전체 페이지 수를 표시해야 할 때 사용합니다.

    사용 예시:
        paginator = OffsetPagination()
        results, pagination_info = paginator.paginate_queryset(
            queryset=Article.objects.all(),
            page=3,
            per_page=20,
        )
    """

    # 기본 페이지 크기
    DEFAULT_PER_PAGE = 20
    # 최소 페이지 크기
    MIN_PER_PAGE = 1
    # 최대 페이지 크기
    MAX_PER_PAGE = 100

    def _validate_params(self, page, per_page):
        """
        페이지네이션 파라미터 유효성 검증 및 보정

        Args:
            page: 요청된 페이지 번호
            per_page: 요청된 페이지 크기

        Returns:
            tuple: (유효한 page, 유효한 per_page)
        """
        try:
            page = max(1, int(page))
        except (TypeError, ValueError):
            page = 1

        try:
            per_page = int(per_page)
        except (TypeError, ValueError):
            per_page = self.DEFAULT_PER_PAGE

        per_page = max(self.MIN_PER_PAGE, min(per_page, self.MAX_PER_PAGE))

        return page, per_page

    def paginate_queryset(self, queryset, page=1, per_page=None):
        """
        쿼리셋을 오프셋 기반으로 페이지네이션합니다.

        Args:
            queryset: Django 쿼리셋
            page: 페이지 번호 (1부터 시작, 기본값: 1)
            per_page: 페이지 크기 (기본값: 20, 범위: 1-100)

        Returns:
            tuple: (results, pagination_info)
                - results: 페이지네이션된 레코드 리스트
                - pagination_info: 페이지네이션 메타 정보 딕셔너리
                    {
                        "type": "offset",
                        "current_page": int,
                        "per_page": int,
                        "total_pages": int,
                        "total_count": int,
                    }
        """
        per_page = per_page if per_page else self.DEFAULT_PER_PAGE
        page, per_page = self._validate_params(page, per_page)

        # 전체 개수 조회
        total_count = queryset.count()

        # 전체 페이지 수 계산
        total_pages = math.ceil(total_count / per_page) if total_count > 0 else 1

        # 페이지 번호가 전체 페이지 수를 초과하면 마지막 페이지로 보정
        if page > total_pages:
            page = total_pages

        # 오프셋 계산 및 데이터 슬라이싱
        offset = (page - 1) * per_page
        results = list(queryset[offset:offset + per_page])

        # 페이지네이션 메타 정보
        pagination_info = {
            'type': 'offset',
            'current_page': page,
            'per_page': per_page,
            'total_pages': total_pages,
            'total_count': total_count,
        }

        return results, pagination_info
