from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="DailyReportSnapshot",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("report_date", models.DateField(db_index=True, unique=True, verbose_name="리포트 날짜")),
                ("payload", models.JSONField(verbose_name="리포트 JSON")),
                ("analysis_engine", models.CharField(max_length=20, verbose_name="분석 엔진")),
                ("total_articles", models.IntegerField(default=0, verbose_name="전체 기사 수")),
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="생성 시각")),
                ("updated_at", models.DateTimeField(auto_now=True, verbose_name="수정 시각")),
            ],
            options={
                "verbose_name": "일일 리포트 스냅샷",
                "verbose_name_plural": "일일 리포트 스냅샷",
                "db_table": "mynews_daily_report_snapshot",
                "ordering": ["-report_date"],
            },
        ),
    ]
