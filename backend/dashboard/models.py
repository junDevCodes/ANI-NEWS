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
