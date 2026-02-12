"""dashboard 앱 URL 설정."""

from django.urls import path

from dashboard.views import AdminDailyReportView, DashboardStatsView, DashboardView

app_name = "dashboard"

urlpatterns = [
    path("", DashboardView.as_view(), name="dashboard"),
    path("stats", DashboardStatsView.as_view(), name="dashboard-stats"),
    path("admin/daily", AdminDailyReportView.as_view(), name="dashboard-admin-daily"),
]
