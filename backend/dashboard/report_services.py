"""관리자 리포트 실시간 집계 서비스.

일/주/월/년 스냅샷이 없을 때 기사 원천 데이터에서
리포트 payload를 즉시 계산해 반환한다.
"""

from collections import Counter
from datetime import timedelta

from django.apps import apps
from django.db.models import Count
from django.db.models.functions import ExtractHour


class AdminReportQueryService:
    """관리자 리포트 실시간 집계 서비스."""

    TOP_KEYWORD_LIMIT = 10
    SOURCE_LIMIT = 10

    def __init__(self):
        self.Article = apps.get_model("articles", "Article")
        self.ArticleKeyword = apps.get_model("articles", "ArticleKeyword")

    def build_daily_report(self, report_date):
        """일간 리포트 payload를 생성한다."""
        article_qs = self._article_queryset(report_date, report_date)
        current_counter = self._keyword_counter(article_qs)
        top_keywords = self._top_keywords_from_counter(current_counter)
        trend_keywords = self._build_trend_keywords(
            current_counter=current_counter,
            period_start=report_date,
            period_end=report_date,
        )

        return {
            "report_date": report_date.isoformat(),
            "total_articles": article_qs.count(),
            "analysis_engine": "query",
            "category_counts": self._category_counts(article_qs),
            "top_keywords": top_keywords,
            "trend_keywords": trend_keywords,
            "hourly_distribution": self._hourly_distribution(article_qs),
            "source_counts": self._source_counts(article_qs),
        }

    def build_periodic_report(self, period_type, report_date, period_start, period_end):
        """기간 리포트 payload를 생성한다."""
        article_qs = self._article_queryset(period_start, period_end)
        current_counter = self._keyword_counter(article_qs)
        top_keywords = self._top_keywords_from_counter(current_counter)
        trend_keywords = self._build_trend_keywords(
            current_counter=current_counter,
            period_start=period_start,
            period_end=period_end,
        )

        return {
            "report_date": report_date.isoformat(),
            "period_type": period_type,
            "period_start": period_start.isoformat(),
            "period_end": period_end.isoformat(),
            "total_articles": article_qs.count(),
            "analysis_engine": "query",
            "category_counts": self._category_counts(article_qs),
            "top_keywords": top_keywords,
            "trend_keywords": trend_keywords,
            "hourly_distribution": self._hourly_distribution(article_qs),
            "source_counts": self._source_counts(article_qs),
        }

    def _article_queryset(self, from_date, to_date):
        return self.Article.objects.filter(
            created_at__date__range=(from_date, to_date),
            deleted_at__isnull=True,
        )

    def _category_counts(self, article_qs):
        rows = (
            article_qs.values("category__name")
            .annotate(count=Count("id"))
            .order_by("-count", "category__name")
        )
        result = {}
        for row in rows:
            name = row["category__name"] or "미분류"
            result[name] = int(row["count"])
        return result

    def _source_counts(self, article_qs):
        rows = (
            article_qs.values("source__name")
            .annotate(count=Count("id"))
            .order_by("-count", "source__name")[: self.SOURCE_LIMIT]
        )
        result = {}
        for row in rows:
            source_name = row["source__name"] or "미확인 출처"
            result[source_name] = int(row["count"])
        return result

    def _hourly_distribution(self, article_qs):
        rows = (
            article_qs.annotate(hour=ExtractHour("created_at"))
            .values("hour")
            .annotate(count=Count("id"))
            .order_by("hour")
        )
        result = {}
        for row in rows:
            hour = row["hour"]
            if hour is None:
                continue
            result[str(hour)] = int(row["count"])
        return result

    def _keyword_counter(self, article_qs):
        rows = (
            self.ArticleKeyword.objects.filter(article_id__in=article_qs.values("id"))
            .values("keyword__name")
            .annotate(count=Count("id"))
            .order_by("-count", "keyword__name")
        )
        counter = Counter()
        for row in rows:
            name = row["keyword__name"]
            if not name:
                continue
            counter[name] = int(row["count"])
        return counter

    def _top_keywords_from_counter(self, counter):
        return [
            {"keyword": keyword, "count": count}
            for keyword, count in counter.most_common(self.TOP_KEYWORD_LIMIT)
        ]

    def _build_trend_keywords(self, current_counter, period_start, period_end):
        if not current_counter:
            return []

        days = (period_end - period_start).days + 1
        baseline_end = period_start - timedelta(days=1)
        baseline_start = baseline_end - timedelta(days=days - 1)
        baseline_qs = self._article_queryset(baseline_start, baseline_end)
        baseline_counter = self._keyword_counter(baseline_qs)

        ranked = []
        for keyword, current_count in current_counter.items():
            baseline_count = baseline_counter.get(keyword, 0)
            trend_score = current_count - baseline_count if baseline_count else current_count
            if trend_score <= 0:
                continue
            ranked.append((keyword, trend_score, current_count))

        if not ranked:
            return self._top_keywords_from_counter(current_counter)

        ranked.sort(key=lambda row: (-row[1], -row[2], row[0]))
        return [
            {"keyword": keyword, "count": count}
            for keyword, _trend_score, count in ranked[: self.TOP_KEYWORD_LIMIT]
        ]
