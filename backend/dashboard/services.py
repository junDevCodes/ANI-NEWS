"""
dashboard 앱 서비스 모듈

Analytics Overview 비즈니스 로직을 캡슐화합니다.
뷰는 요청/캐시/응답만 담당하고 이 서비스가 집계 쿼리를 수행합니다.
"""

import datetime
import logging

from django.apps import apps
from django.db.models import Case, Count, Sum, When
from django.db.models.functions import ExtractHour, Length, TruncDate
from django.utils import timezone

logger = logging.getLogger("django")

# ============================================================
# 카테고리 색상 팔레트
# ============================================================

CATEGORY_COLORS = {
    "정치": "#EF4444",
    "경제": "#F59E0B",
    "사회": "#10B981",
    "생활/문화": "#6366F1",
    "IT/과학": "#3B82F6",
    "세계": "#8B5CF6",
    "오피니언": "#EC4899",
    "스포츠": "#14B8A6",
    "연예": "#F97316",
}

# 기본 팔레트 (매핑에 없는 카테고리용)
_DEFAULT_PALETTE = [
    "#6366F1", "#3B82F6", "#10B981", "#F59E0B", "#EF4444",
    "#8B5CF6", "#EC4899", "#14B8A6", "#F97316", "#06B6D4",
]

# 키워드 클라우드 색상 팔레트
_KEYWORD_PALETTE = [
    "#3B82F6", "#6366F1", "#8B5CF6", "#EC4899", "#EF4444",
    "#F59E0B", "#10B981", "#14B8A6", "#F97316", "#06B6D4",
]


# ============================================================
# AnalyticsOverviewService
# ============================================================

class AnalyticsOverviewService:
    """사용자 뉴스 소비 통계를 집계하는 서비스

    Args:
        user_id: 통계를 조회할 사용자 ID
    """

    def __init__(self, user_id: int):
        self.user_id = user_id
        self.UserArticleInteraction = apps.get_model(
            "articles", "UserArticleInteraction"
        )
        self.ArticleKeyword = apps.get_model("articles", "ArticleKeyword")

    # --------------------------------------------------------
    # 공개 API
    # --------------------------------------------------------

    def get_overview(self) -> dict:
        """5개 섹션(summary, interestDistribution, timeline, keywordCloud, activityHeatmap)을 반환한다."""
        return {
            "summary": self._build_summary(),
            "interestDistribution": self._build_interest_distribution(),
            "timeline": self._build_timeline(),
            "keywordCloud": self._build_keyword_cloud(),
            "activityHeatmap": self._build_activity_heatmap(),
        }

    # --------------------------------------------------------
    # Summary
    # --------------------------------------------------------

    def _read_interactions(self):
        """현재 사용자의 read 상호작용 쿼리셋을 반환한다."""
        return self.UserArticleInteraction.objects.filter(
            user_id=self.user_id,
            interaction_type="read",
            article__deleted_at__isnull=True,
        )

    def _all_interactions(self):
        """현재 사용자의 모든 상호작용 쿼리셋을 반환한다."""
        return self.UserArticleInteraction.objects.filter(
            user_id=self.user_id,
            article__deleted_at__isnull=True,
        )

    def _build_summary(self) -> dict:
        now = timezone.now()
        month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

        reads = self._read_interactions()

        # 이번 달 읽은 기사 수 (distinct article_id)
        monthly_count = (
            reads.filter(interaction_date__gte=month_start)
            .values("article_id")
            .distinct()
            .count()
        )

        # 최다 카테고리
        top_cat_row = (
            reads.values("article__category__name")
            .annotate(cnt=Count("article_id", distinct=True))
            .order_by("-cnt")
            .first()
        )
        top_category = (
            top_cat_row["article__category__name"] if top_cat_row else None
        )

        # 실제 읽기 시간 (reading_duration_seconds 합산)
        total_seconds = reads.aggregate(
            total=Sum("reading_duration_seconds")
        )["total"] or 0

        if total_seconds > 0:
            total_minutes = total_seconds // 60
        else:
            # fallback: reading_duration_seconds=0이면 기존 content 길이 추정치 사용
            Article = apps.get_model("articles", "Article")
            read_article_ids = reads.values_list("article_id", flat=True).distinct()
            total_chars = (
                Article.objects.filter(id__in=read_article_ids)
                .annotate(content_length=Length("content"))
                .aggregate(total=Sum("content_length"))
            )["total"] or 0
            total_minutes = total_chars // 500

        # 연속 읽기 일수 (streak)
        reading_streak = self._calculate_reading_streak()

        return {
            "monthlyArticleCount": monthly_count,
            "topCategory": top_category,
            "totalReadingMinutes": total_minutes,
            "readingStreak": reading_streak,
        }

    def _calculate_reading_streak(self) -> int:
        """오늘부터 역순으로 연속 읽기 일수를 카운트한다."""
        reads = self._read_interactions()
        today = timezone.now().date()

        # 날짜별 읽기 기록 조회 (중복 제거, 내림차순)
        read_dates = (
            reads.annotate(date=TruncDate("interaction_date"))
            .values("date")
            .distinct()
            .order_by("-date")
        )
        date_set = {row["date"] for row in read_dates if row["date"]}

        if not date_set:
            return 0

        streak = 0
        current = today
        while current in date_set:
            streak += 1
            current -= datetime.timedelta(days=1)

        return streak

    # --------------------------------------------------------
    # Interest Distribution (가중치 기반)
    # --------------------------------------------------------

    def _build_interest_distribution(self) -> list:
        """가중치 기반 관심 분포를 계산한다.

        가중치: like×3 + read×1 + duration_min×0.5
        """
        interactions = self._all_interactions()

        rows = (
            interactions.values("article__category__name")
            .annotate(
                like_score=Count(
                    Case(When(interaction_type="like", then=1)),
                ),
                read_score=Count(
                    Case(When(interaction_type="read", then=1)),
                ),
                duration_total=Sum(
                    Case(
                        When(interaction_type="read", then="reading_duration_seconds"),
                        default=0,
                    ),
                ),
            )
            .order_by()
        )

        # 가중치 점수 계산
        scored = []
        for row in rows:
            likes = row["like_score"] or 0
            reads = row["read_score"] or 0
            duration_min = (row["duration_total"] or 0) / 60.0
            score = likes * 3 + reads * 1 + duration_min * 0.5
            if score > 0:
                scored.append({
                    "category": row["article__category__name"] or "미분류",
                    "score": score,
                })

        # 점수 내림차순 정렬
        scored.sort(key=lambda x: x["score"], reverse=True)

        total = sum(s["score"] for s in scored)
        if total == 0:
            return []

        result = []
        assigned = 0
        for idx, item in enumerate(scored):
            if idx < len(scored) - 1:
                ratio = round(item["score"] * 100 / total)
            else:
                # 마지막 항목: 반올림 오차 보정
                ratio = 100 - assigned
            assigned += ratio

            color = CATEGORY_COLORS.get(
                item["category"], _DEFAULT_PALETTE[idx % len(_DEFAULT_PALETTE)]
            )
            result.append({
                "category": item["category"],
                "ratio": ratio,
                "color": color,
            })

        return result

    # --------------------------------------------------------
    # Timeline
    # --------------------------------------------------------

    def _build_timeline(self) -> list:
        reads = (
            self._read_interactions()
            .select_related("article", "article__category")
            .order_by("-interaction_date")[:20]
        )

        timeline = []
        for interaction in reads:
            article = interaction.article

            # 실제 읽기 시간 사용, fallback으로 content 길이 추정
            if interaction.reading_duration_seconds > 0:
                duration = max(interaction.reading_duration_seconds // 60, 1)
            else:
                content_len = len(article.content) if article.content else 0
                duration = max(content_len // 500, 1) if content_len > 0 else 0

            timeline.append({
                "id": article.id,
                "title": article.title,
                "category": (
                    article.category.name if article.category else "미분류"
                ),
                "readDurationMinutes": duration,
                "viewedAt": interaction.interaction_date.isoformat(),
                "thumbnailUrl": article.image_url or None,
            })

        return timeline

    # --------------------------------------------------------
    # Keyword Cloud
    # --------------------------------------------------------

    def _build_keyword_cloud(self) -> list:
        # 읽은 기사 ID 목록
        read_article_ids = (
            self._read_interactions()
            .values_list("article_id", flat=True)
            .distinct()
        )

        if not read_article_ids:
            return []

        # 키워드별 등장 횟수 (상위 30개)
        rows = (
            self.ArticleKeyword.objects.filter(article_id__in=read_article_ids)
            .values("keyword__name")
            .annotate(cnt=Count("keyword_id"))
            .order_by("-cnt")[:30]
        )

        row_list = list(rows)
        if not row_list:
            return []

        # 선형 정규화: min→1, max→12
        max_cnt = row_list[0]["cnt"]
        min_cnt = row_list[-1]["cnt"]
        span = max_cnt - min_cnt if max_cnt != min_cnt else 1

        result = []
        for idx, row in enumerate(row_list):
            normalized = (row["cnt"] - min_cnt) / span
            weight = round(1 + normalized * 11)
            weight = max(1, min(12, weight))  # 안전 클램프

            color = _KEYWORD_PALETTE[idx % len(_KEYWORD_PALETTE)]
            result.append({
                "keyword": row["keyword__name"],
                "weight": weight,
                "color": color,
            })

        return result

    # --------------------------------------------------------
    # Activity Heatmap
    # --------------------------------------------------------

    def _build_activity_heatmap(self) -> list:
        """최근 7일 시간대별(0~23시) 읽기 횟수 히트맵을 생성한다."""
        now = timezone.now()
        week_ago = now - datetime.timedelta(days=7)

        reads = self._read_interactions().filter(
            interaction_date__gte=week_ago,
        )

        rows = (
            reads.annotate(
                date=TruncDate("interaction_date"),
                hour=ExtractHour("interaction_date"),
            )
            .values("date", "hour")
            .annotate(count=Count("id"))
            .order_by("date", "hour")
        )

        return [
            {
                "date": row["date"].isoformat() if row["date"] else None,
                "hour": row["hour"],
                "count": row["count"],
            }
            for row in rows
        ]
