"""관리자 통계 API 뷰

4개 엔드포인트:
- GET /admin/stats/overview  — 오늘 vs 어제 + 변동률
- GET /admin/stats/users     — 기간별 사용자 활동 추이
- GET /admin/stats/content   — 기간별 콘텐츠 + 카테고리 분포 + Top 10
- GET /admin/stats/system    — DB/ES 상태 + 시스템 카운트
"""

import logging

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.views import APIView

from common.cache import cache_get, cache_set
from common.response import success_response
from dashboard.admin_serializers import (
    AdminContentStatsSerializer,
    AdminOverviewSerializer,
    AdminSystemSerializer,
    AdminUserStatsSerializer,
)
from dashboard.admin_services import AdminStatsService
from dashboard.permissions import IsAdminStaff
from dashboard.utils import parse_period

logger = logging.getLogger("dashboard")


# ============================================================
# 캐시 TTL
# ============================================================

TTL_ADMIN_OVERVIEW = 30         # 30초
TTL_ADMIN_STATS = 60            # 1분
TTL_ADMIN_SYSTEM = 30           # 30초


# ============================================================
# 캐시 키 함수
# ============================================================

def _overview_cache_key():
    return "ani:admin:overview"


def _users_cache_key(from_date, to_date):
    return f"ani:admin:users:{from_date}:{to_date}"


def _content_cache_key(from_date, to_date):
    return f"ani:admin:content:{from_date}:{to_date}"


def _system_cache_key():
    return "ani:admin:system"


# ============================================================
# Overview
# ============================================================

class AdminOverviewView(APIView):
    """관리자 플랫폼 개요 API

    오늘 vs 어제 비교 데이터와 변동률을 반환합니다.
    캐시 TTL: 30초
    """

    permission_classes = [IsAdminStaff]

    @extend_schema(
        tags=["admin-stats"],
        summary="관리자 플랫폼 개요 조회",
        description="오늘/어제 비교 지표, 변동률, 누적 지표를 반환합니다.",
        responses={200: AdminOverviewSerializer},
    )
    def get(self, request):
        cache_key = _overview_cache_key()
        cached = cache_get(cache_key)
        if cached is not None:
            return success_response(data=cached, request=request)

        data = AdminStatsService.get_overview()
        serializer = AdminOverviewSerializer(data)
        result = serializer.data

        cache_set(cache_key, result, TTL_ADMIN_OVERVIEW)
        return success_response(data=result, request=request)


# ============================================================
# Users
# ============================================================

class AdminUserStatsView(APIView):
    """관리자 사용자 활동 통계 API

    기간별 일별 DAU, 신규가입, 활성 독자/좋아요/채팅 사용자 수를 반환합니다.
    캐시 TTL: 1분
    """

    permission_classes = [IsAdminStaff]

    @extend_schema(
        tags=["admin-stats"],
        summary="관리자 사용자 활동 통계 조회",
        description="기간별 일별 사용자 활동 추이와 요약을 반환합니다.",
        parameters=[
            OpenApiParameter(
                name="period",
                type=str,
                description="기간 (1d, 7d, 30d, 90d, 365d). 기본값: 7d",
            ),
        ],
        responses={200: AdminUserStatsSerializer},
    )
    def get(self, request):
        period = request.query_params.get("period", "7d")
        from_date, to_date = parse_period(period)

        cache_key = _users_cache_key(from_date, to_date)
        cached = cache_get(cache_key)
        if cached is not None:
            return success_response(data=cached, request=request)

        # 1일 기간: 시간별(0~23시) 데이터 반환
        if from_date == to_date:
            data = AdminStatsService.get_user_stats_hourly(from_date)
        else:
            data = AdminStatsService.get_user_stats(from_date, to_date)

        serializer = AdminUserStatsSerializer(data)
        result = serializer.data

        cache_set(cache_key, result, TTL_ADMIN_STATS)
        return success_response(data=result, request=request)


# ============================================================
# Content
# ============================================================

class AdminContentStatsView(APIView):
    """관리자 콘텐츠 통계 API

    기간별 일별 수집량, 카테고리 분포, 인기 기사 Top 10을 반환합니다.
    캐시 TTL: 1분
    """

    permission_classes = [IsAdminStaff]

    @extend_schema(
        tags=["admin-stats"],
        summary="관리자 콘텐츠 통계 조회",
        description="기간별 콘텐츠 수집 추이, 카테고리 분포, 인기 기사를 반환합니다.",
        parameters=[
            OpenApiParameter(
                name="period",
                type=str,
                description="기간 (1d, 7d, 30d, 90d, 365d). 기본값: 7d",
            ),
        ],
        responses={200: AdminContentStatsSerializer},
    )
    def get(self, request):
        period = request.query_params.get("period", "7d")
        from_date, to_date = parse_period(period)

        cache_key = _content_cache_key(from_date, to_date)
        cached = cache_get(cache_key)
        if cached is not None:
            return success_response(data=cached, request=request)

        # 1일 기간: 시간별(0~23시) 데이터 반환
        if from_date == to_date:
            data = AdminStatsService.get_content_stats_hourly(from_date)
        else:
            data = AdminStatsService.get_content_stats(from_date, to_date)

        serializer = AdminContentStatsSerializer(data)
        result = serializer.data

        cache_set(cache_key, result, TTL_ADMIN_STATS)
        return success_response(data=result, request=request)


# ============================================================
# System
# ============================================================

class AdminSystemView(APIView):
    """관리자 시스템 상태 API

    DB/ES 연결 상태, 레이턴시, 총 기사/사용자/카테고리/세션 수를 반환합니다.
    캐시 TTL: 30초
    """

    permission_classes = [IsAdminStaff]

    @extend_schema(
        tags=["admin-stats"],
        summary="관리자 시스템 상태 조회",
        description="DB/ES 연결 상태와 시스템 카운트를 반환합니다.",
        responses={200: AdminSystemSerializer},
    )
    def get(self, request):
        cache_key = _system_cache_key()
        cached = cache_get(cache_key)
        if cached is not None:
            return success_response(data=cached, request=request)

        data = AdminStatsService.get_system_status()
        serializer = AdminSystemSerializer(data)
        result = serializer.data

        cache_set(cache_key, result, TTL_ADMIN_SYSTEM)
        return success_response(data=result, request=request)
