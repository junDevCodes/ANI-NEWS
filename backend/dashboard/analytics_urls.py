"""
analytics URL 설정

사용자 분석 관련 API 엔드포인트를 정의합니다.
"""

from django.urls import path

from dashboard.views import AnalyticsOverviewView

app_name = 'analytics'

urlpatterns = [
    # 분석 개요 조회
    path('overview', AnalyticsOverviewView.as_view(), name='analytics-overview'),
]
