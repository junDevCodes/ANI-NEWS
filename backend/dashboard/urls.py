"""
dashboard 앱 URL 설정

대시보드 관련 API 엔드포인트를 정의합니다.
"""

from django.urls import path

from dashboard.views import DashboardStatsView, DashboardView

app_name = 'dashboard'

urlpatterns = [
    # 대시보드 종합 데이터 조회
    path('', DashboardView.as_view(), name='dashboard'),
    # 대시보드 요약 통계 조회
    path('stats', DashboardStatsView.as_view(), name='dashboard-stats'),
]
