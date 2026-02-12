"""dashboard 앱 URL 설정."""

from django.urls import path

from dashboard.views import (
    AdminDailyReportGenerateView,
    AdminDailyReportView,
    AdminPeriodicReportView,
    AdminReportGenerateView,
    DashboardStatsView,
    DashboardView,
)

app_name = "dashboard"

urlpatterns = [
    path("", DashboardView.as_view(), name="dashboard"),
    path("stats", DashboardStatsView.as_view(), name="dashboard-stats"),
    path("admin/daily", AdminDailyReportView.as_view(), name="dashboard-admin-daily"),
    path("admin/periodic", AdminPeriodicReportView.as_view(), name="dashboard-admin-periodic"),
    path(
        "admin/daily/generate",
        AdminDailyReportGenerateView.as_view(),
        name="dashboard-admin-daily-generate",
    ),
    path(
        "admin/report/generate",
        AdminReportGenerateView.as_view(),
        name="dashboard-admin-report-generate",
    ),
]
