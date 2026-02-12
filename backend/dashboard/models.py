from django.db import models


class DailyReportSnapshot(models.Model):
    """일일 리포트 스냅샷."""

    report_date = models.DateField("리포트 날짜", unique=True, db_index=True)
    payload = models.JSONField("리포트 JSON")
    analysis_engine = models.CharField("분석 엔진", max_length=20)
    total_articles = models.IntegerField("전체 기사 수", default=0)
    created_at = models.DateTimeField("생성 시각", auto_now_add=True)
    updated_at = models.DateTimeField("수정 시각", auto_now=True)

    class Meta:
        db_table = "mynews_daily_report_snapshot"
        ordering = ["-report_date"]
        verbose_name = "일일 리포트 스냅샷"
        verbose_name_plural = "일일 리포트 스냅샷"

    def __str__(self):
        return f"{self.report_date} 일일 리포트"


class PeriodicReportSnapshot(models.Model):
    """기간 리포트 스냅샷."""

    PERIOD_WEEK = "week"
    PERIOD_MONTH = "month"
    PERIOD_YEAR = "year"
    PERIOD_CHOICES = [
        (PERIOD_WEEK, "주간"),
        (PERIOD_MONTH, "월간"),
        (PERIOD_YEAR, "연간"),
    ]

    period_type = models.CharField("기간 타입", max_length=10, choices=PERIOD_CHOICES)
    period_start = models.DateField("구간 시작일", db_index=True)
    period_end = models.DateField("구간 종료일", db_index=True)
    payload = models.JSONField("리포트 JSON")
    analysis_engine = models.CharField("분석 엔진", max_length=20, default="rollup")
    total_articles = models.IntegerField("전체 기사 수", default=0)
    created_at = models.DateTimeField("생성 시각", auto_now_add=True)
    updated_at = models.DateTimeField("수정 시각", auto_now=True)

    class Meta:
        db_table = "mynews_period_report_snapshot"
        ordering = ["-period_end", "period_type"]
        verbose_name = "기간 리포트 스냅샷"
        verbose_name_plural = "기간 리포트 스냅샷"
        constraints = [
            models.UniqueConstraint(
                fields=["period_type", "period_start", "period_end"],
                name="uniq_period_report_snapshot",
            ),
        ]

    def __str__(self):
        return f"{self.period_type}:{self.period_start}~{self.period_end}"
