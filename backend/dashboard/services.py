"""
dashboard 앱 서비스 모듈

Analytics Overview 비즈니스 로직을 캡슐화합니다.
뷰는 요청/캐시/응답만 담당하고 이 서비스가 집계 쿼리를 수행합니다.
"""

import logging

from django.apps import apps
from django.db.models import Count, Sum
from django.db.models.functions import Length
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
        """4개 섹션(summary, interestDistribution, timeline, keywordCloud)을 반환한다."""
        return {
            "summary": self._build_summary(),
            "interestDistribution": self._build_interest_distribution(),
            "timeline": self._build_timeline(),
            "keywordCloud": self._build_keyword_cloud(),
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

        # 읽기 시간 추정 (content 길이 합산 / 500자)
        Article = apps.get_model("articles", "Article")
        read_article_ids = reads.values_list("article_id", flat=True).distinct()
        total_chars = (
            Article.objects.filter(id__in=read_article_ids)
            .annotate(content_length=Length("content"))
            .aggregate(total=Sum("content_length"))
        )["total"] or 0
        total_minutes = total_chars // 500

        return {
            "monthlyArticleCount": monthly_count,
            "topCategory": top_category,
            "totalReadingMinutes": total_minutes,
        }

    # --------------------------------------------------------
    # Interest Distribution
    # --------------------------------------------------------

    def _build_interest_distribution(self) -> list:
        reads = self._read_interactions()
        rows = (
            reads.values("article__category__name")
            .annotate(cnt=Count("article_id", distinct=True))
            .order_by("-cnt")
        )

        total = sum(r["cnt"] for r in rows)
        if total == 0:
            return []

        result = []
        assigned = 0
        row_list = list(rows)

        for idx, row in enumerate(row_list):
            cat_name = row["article__category__name"] or "미분류"
            if idx < len(row_list) - 1:
                ratio = round(row["cnt"] * 100 / total)
            else:
                # 마지막 항목: 반올림 오차 보정
                ratio = 100 - assigned
            assigned += ratio

            color = CATEGORY_COLORS.get(
                cat_name, _DEFAULT_PALETTE[idx % len(_DEFAULT_PALETTE)]
            )
            result.append({
                "category": cat_name,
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
