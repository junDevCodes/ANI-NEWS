"""
dashboard 앱 모델 모듈

관리자 플랫폼 통계를 위한 사전집계(pre-aggregation) 모델을 정의합니다.
Airflow DAG에 의해 일별로 집계되며, 관리자 API에서 조회합니다.
"""
from django.conf import settings
from django.db import models
from django.db.models import Case, Count, Sum, When


# ============================================================
# 1. DailyPlatformStats — 일별 플랫폼 전체 통계
# ============================================================

class DailyPlatformStats(models.Model):
    """일별 플랫폼 전체 통계

    매일 새벽 Airflow DAG에 의해 집계되는 플랫폼 수준 지표.
    stat_date가 unique하므로 update_or_create로 멱등 집계한다.
    """

    # 집계 날짜 (UNIQUE — 하루에 1건만)
    stat_date = models.DateField("집계 날짜", unique=True, db_index=True)

    # 사용자 지표
    dau = models.IntegerField("일간 활성 사용자(DAU)", default=0)
    new_users = models.IntegerField("신규 가입자 수", default=0)
    total_users = models.IntegerField("누적 사용자 수", default=0)

    # 기사 지표
    articles_collected = models.IntegerField("당일 수집 기사 수", default=0)
    total_articles = models.IntegerField("누적 기사 수", default=0)

    # 상호작용 지표
    total_reads = models.IntegerField("당일 읽기 수", default=0)
    total_likes = models.IntegerField("당일 좋아요 수", default=0)

    # 채팅 지표
    total_chat_sessions = models.IntegerField("당일 채팅 세션 수", default=0)
    total_chat_messages = models.IntegerField("당일 채팅 메시지 수", default=0)

    # 메타
    created_at = models.DateTimeField("생성시각", auto_now_add=True)
    updated_at = models.DateTimeField("수정시각", auto_now=True)

    class Meta:
        db_table = "mynews_daily_platform_stats"
        ordering = ["-stat_date"]
        verbose_name = "일별 플랫폼 통계"
        verbose_name_plural = "일별 플랫폼 통계"

    def __str__(self):
        return f"플랫폼 통계 {self.stat_date} (DAU={self.dau})"


# ============================================================
# 2. DailyContentStats — 일별 × 카테고리 콘텐츠 통계
# ============================================================

class DailyContentStats(models.Model):
    """일별 카테고리별 콘텐츠 통계

    카테고리가 None이면 전체 합산 행을 의미한다.
    (stat_date, category) 조합으로 unique.
    """

    # 집계 날짜
    stat_date = models.DateField("집계 날짜", db_index=True)

    # 카테고리 (null=전체 합산)
    category = models.ForeignKey(
        "articles.Category",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="daily_content_stats",
        verbose_name="카테고리",
    )

    # 콘텐츠 지표
    articles_collected = models.IntegerField("수집 기사 수", default=0)
    articles_read = models.IntegerField("읽힌 기사 수 (distinct)", default=0)
    articles_liked = models.IntegerField("좋아요된 기사 수", default=0)
    total_views = models.IntegerField("총 조회수", default=0)

    # 메타
    created_at = models.DateTimeField("생성시각", auto_now_add=True)
    updated_at = models.DateTimeField("수정시각", auto_now=True)

    class Meta:
        db_table = "mynews_daily_content_stats"
        ordering = ["-stat_date"]
        unique_together = ["stat_date", "category"]
        verbose_name = "일별 콘텐츠 통계"
        verbose_name_plural = "일별 콘텐츠 통계"

    def __str__(self):
        cat_name = self.category.name if self.category else "전체"
        return f"콘텐츠 통계 {self.stat_date} [{cat_name}]"


# ============================================================
# 3. DailyUserActivityStats — 일별 사용자 참여도 통계
# ============================================================

class DailyUserActivityStats(models.Model):
    """일별 사용자 참여도 통계

    읽기/좋아요/채팅 참여 사용자 수와 사용자당 평균 지표.
    stat_date가 unique.
    """

    # 집계 날짜 (UNIQUE — 하루에 1건만)
    stat_date = models.DateField("집계 날짜", unique=True, db_index=True)

    # 참여 사용자 수
    active_readers = models.IntegerField("읽기 참여 사용자 수", default=0)
    active_likers = models.IntegerField("좋아요 참여 사용자 수", default=0)
    active_chatters = models.IntegerField("채팅 참여 사용자 수", default=0)

    # 사용자당 평균 지표
    avg_reads_per_user = models.DecimalField(
        "사용자당 평균 읽기 수",
        max_digits=8, decimal_places=2, default=0,
    )
    avg_likes_per_user = models.DecimalField(
        "사용자당 평균 좋아요 수",
        max_digits=8, decimal_places=2, default=0,
    )
    avg_messages_per_session = models.DecimalField(
        "세션당 평균 메시지 수",
        max_digits=8, decimal_places=2, default=0,
    )

    # 메타
    created_at = models.DateTimeField("생성시각", auto_now_add=True)
    updated_at = models.DateTimeField("수정시각", auto_now=True)

    class Meta:
        db_table = "mynews_daily_user_activity_stats"
        ordering = ["-stat_date"]
        verbose_name = "일별 사용자 활동 통계"
        verbose_name_plural = "일별 사용자 활동 통계"

    def __str__(self):
        return (
            f"사용자 활동 {self.stat_date} "
            f"(독자={self.active_readers}, 좋아요={self.active_likers})"
        )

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


class UserCategoryWeight(models.Model):
    """사용자별 카테고리 가중치 (사전 집계)."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="category_weights",
    )
    category = models.ForeignKey(
        "articles.Category",
        on_delete=models.CASCADE,
        related_name="user_weights",
    )
    weight = models.FloatField("가중치", default=0.0)
    like_count = models.IntegerField("좋아요 수", default=0)
    read_count = models.IntegerField("읽기 수", default=0)
    total_duration_seconds = models.IntegerField("총 읽기 시간(초)", default=0)
    updated_at = models.DateTimeField("갱신시각", auto_now=True)

    class Meta:
        db_table = "dashboard_user_category_weight"
        unique_together = ["user", "category"]
        verbose_name = "사용자 카테고리 가중치"
        verbose_name_plural = "사용자 카테고리 가중치 목록"

    def __str__(self):
        return f"User({self.user_id})-Cat({self.category_id}): {self.weight:.2f}"

    @classmethod
    def recalculate_for_user(cls, user_id: int):
        """인터랙션 테이블에서 사용자의 카테고리 가중치를 재계산한다."""
        from django.apps import apps

        interaction = apps.get_model("articles", "UserArticleInteraction")

        rows = (
            interaction.objects.filter(
                user_id=user_id,
                article__deleted_at__isnull=True,
                article__category__isnull=False,
            )
            .values("article__category_id")
            .annotate(
                like_count=Count(Case(When(interaction_type="like", then=1))),
                read_count=Count(Case(When(interaction_type="read", then=1))),
                total_duration=Sum(
                    Case(
                        When(interaction_type="read", then="reading_duration_seconds"),
                        default=0,
                    ),
                ),
            )
        )

        raw_scores = {}
        for row in rows:
            category_id = row["article__category_id"]
            likes = row["like_count"] or 0
            reads = row["read_count"] or 0
            duration_min = (row["total_duration"] or 0) / 60.0
            raw = likes * 3 + reads + duration_min * 0.5
            raw_scores[category_id] = {
                "raw": raw,
                "like_count": likes,
                "read_count": reads,
                "total_duration": row["total_duration"] or 0,
            }

        max_raw = max((value["raw"] for value in raw_scores.values()), default=0)
        if max_raw == 0:
            max_raw = 1

        for category_id, data in raw_scores.items():
            normalized_weight = data["raw"] / max_raw
            cls.objects.update_or_create(
                user_id=user_id,
                category_id=category_id,
                defaults={
                    "weight": round(normalized_weight, 4),
                    "like_count": data["like_count"],
                    "read_count": data["read_count"],
                    "total_duration_seconds": data["total_duration"],
                },
            )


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
