"""관리자 통계 URL 패턴"""

from django.urls import path

from dashboard.admin_views import (
    AdminContentStatsView,
    AdminOverviewView,
    AdminSystemView,
    AdminUserStatsView,
)

app_name = "admin-stats"

urlpatterns = [
    path("overview", AdminOverviewView.as_view(), name="admin-overview"),
    path("users", AdminUserStatsView.as_view(), name="admin-users"),
    path("content", AdminContentStatsView.as_view(), name="admin-content"),
    path("system", AdminSystemView.as_view(), name="admin-system"),
]
