"""
프로젝트 최상위 URL 설정

모든 앱의 API 엔드포인트를 /api/v1/ 네임스페이스 하에 통합합니다.
Swagger/ReDoc 문서를 /api/docs/ 및 /api/redoc/에서 제공합니다.
"""

from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)

urlpatterns = [
    # Django 관리자
    path('admin/', admin.site.urls),

    # ============================================================
    # API v1 엔드포인트
    # ============================================================

    # 인증 관련 (회원가입, 로그인, 로그아웃, 토큰 갱신)
    path('api/v1/auth/', include('accounts.urls')),
    # 기사 관련 (목록, 상세, 검색, 큐레이션, 좋아요, 종목)
    path('api/v1/articles/', include('articles.urls')),
    # 챗봇 관련 (글로벌 채팅, 기사별 채팅, 세션 관리)
    path('api/v1/chat/', include('chat.urls')),
    # 시장 정보 (시장 지수, 트렌딩 종목, 종목 상세)
    path('api/v1/market/', include('market.urls')),
    # 대시보드 (사용자 선호도, 통계)
    path('api/v1/dashboard/', include('dashboard.urls')),
    # 분석 (사용자 뉴스 소비 통계)
    path('api/v1/analytics/', include('dashboard.analytics_urls')),
    # 관리자 통계 (플랫폼 개요, 사용자 활동, 콘텐츠, 시스템)
    path('api/v1/admin/stats/', include('dashboard.admin_stats_urls')),
    # 헬스체크 (서비스 상태, Readiness, Liveness)
    path('api/v1/health/', include('common.health_urls')),

    # ============================================================
    # API 문서 (Swagger / ReDoc)
    # ============================================================

    # OpenAPI 스키마 엔드포인트
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    # Swagger UI
    path(
        'api/docs/',
        SpectacularSwaggerView.as_view(url_name='schema'),
        name='swagger-ui',
    ),
    # ReDoc
    path(
        'api/redoc/',
        SpectacularRedocView.as_view(url_name='schema'),
        name='redoc',
    ),
]
