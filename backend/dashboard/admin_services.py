"""관리자 통계 서비스 계층

사전집계 데이터 조회 + 당일 실시간 보완 + 변동률 계산을 담당한다.
"""

import datetime
import logging
import time

from django.apps import apps
from django.db import connection
from django.db.models import Count, Q, Sum
from django.utils import timezone

from dashboard.models import (
    DailyContentStats,
    DailyPlatformStats,
    DailyUserActivityStats,
)

logger = logging.getLogger("dashboard")


class AdminStatsService:
    """관리자 통계 서비스"""

    # ============================================================
    # Overview
    # ============================================================

    @staticmethod
    def get_overview() -> dict:
        """오늘 vs 어제 비교 + 변동률 + 누적 지표를 반환한다."""
        today = timezone.now().date()
        yesterday = today - datetime.timedelta(days=1)

        today_stats = AdminStatsService._get_day_stats(today)
        yesterday_stats = AdminStatsService._get_day_stats(yesterday)

        change = {}
        for key in today_stats:
            t = today_stats[key]
            y = yesterday_stats[key]
            if y > 0:
                change[key] = round((t - y) / y * 100, 1)
            elif t > 0:
                change[key] = 100.0
            else:
                change[key] = 0.0

        # 누적 지표
        User = apps.get_model("accounts", "User")
        Article = apps.get_model("articles", "Article")
        cumulative = {
            "total_users": User.objects.count(),
            "total_articles": Article.objects.filter(
                deleted_at__isnull=True,
            ).count(),
        }

        return {
            "today": today_stats,
            "yesterday": yesterday_stats,
            "change_percent": change,
            "cumulative": cumulative,
        }

    @staticmethod
    def _get_day_stats(target_date) -> dict:
        """특정 날짜의 플랫폼 통계를 반환한다.

        사전집계가 있으면 사용하고, 없으면 실시간 쿼리로 계산한다.
        """
        try:
            stat = DailyPlatformStats.objects.get(stat_date=target_date)
            return {
                "dau": stat.dau,
                "new_users": stat.new_users,
                "articles_collected": stat.articles_collected,
                "total_reads": stat.total_reads,
                "total_likes": stat.total_likes,
                "total_chat_sessions": stat.total_chat_sessions,
            }
        except DailyPlatformStats.DoesNotExist:
            return AdminStatsService._compute_realtime_stats(target_date)

    @staticmethod
    def _compute_realtime_stats(target_date) -> dict:
        """실시간 쿼리로 해당 날짜 통계를 계산한다."""
        User = apps.get_model("accounts", "User")
        Article = apps.get_model("articles", "Article")
        UserArticleInteraction = apps.get_model(
            "articles", "UserArticleInteraction",
        )
        ChatSession = apps.get_model("chat", "ChatSession")

        dau = (
            UserArticleInteraction.objects.filter(
                interaction_date__date=target_date,
            )
            .values("user_id")
            .distinct()
            .count()
        )

        new_users = User.objects.filter(
            date_joined__date=target_date,
        ).count()

        articles_collected = Article.objects.filter(
            created_at__date=target_date,
        ).count()

        total_reads = UserArticleInteraction.objects.filter(
            interaction_date__date=target_date,
            interaction_type="read",
        ).count()

        total_likes = UserArticleInteraction.objects.filter(
            interaction_date__date=target_date,
            interaction_type="like",
        ).count()

        total_chat_sessions = ChatSession.objects.filter(
            created_at__date=target_date,
        ).count()

        return {
            "dau": dau,
            "new_users": new_users,
            "articles_collected": articles_collected,
            "total_reads": total_reads,
            "total_likes": total_likes,
            "total_chat_sessions": total_chat_sessions,
        }

    # ============================================================
    # Users
    # ============================================================

    @staticmethod
    def get_user_stats(from_date, to_date) -> dict:
        """기간별 일별 사용자 활동 통계를 반환한다."""
        # 사전집계 조회
        platform_qs = DailyPlatformStats.objects.filter(
            stat_date__range=(from_date, to_date),
        ).order_by("stat_date")

        activity_qs = DailyUserActivityStats.objects.filter(
            stat_date__range=(from_date, to_date),
        ).order_by("stat_date")

        # dict로 매핑
        platform_map = {s.stat_date: s for s in platform_qs}
        activity_map = {s.stat_date: s for s in activity_qs}

        daily = []
        total_new = 0
        peak_dau = 0
        peak_date = None
        dau_sum = 0
        day_count = 0

        current = from_date
        while current <= to_date:
            p = platform_map.get(current)
            a = activity_map.get(current)

            if p:
                dau_val = p.dau
                new_val = p.new_users
            elif current == to_date and current == timezone.now().date():
                # 당일: 실시간 보완
                rt = AdminStatsService._compute_realtime_stats(current)
                dau_val = rt["dau"]
                new_val = rt["new_users"]
            else:
                dau_val = 0
                new_val = 0

            daily.append({
                "date": current,
                "dau": dau_val,
                "new_users": new_val,
                "active_readers": a.active_readers if a else 0,
                "active_likers": a.active_likers if a else 0,
                "active_chatters": a.active_chatters if a else 0,
            })

            total_new += new_val
            dau_sum += dau_val
            day_count += 1

            if dau_val > peak_dau:
                peak_dau = dau_val
                peak_date = current

            current += datetime.timedelta(days=1)

        avg_dau = round(dau_sum / day_count, 1) if day_count else 0

        return {
            "daily": daily,
            "summary": {
                "avg_dau": avg_dau,
                "total_new_users": total_new,
                "peak_dau": peak_dau,
                "peak_date": peak_date,
            },
        }

    # ============================================================
    # Content
    # ============================================================

    @staticmethod
    def get_content_stats(from_date, to_date) -> dict:
        """기간별 콘텐츠 통계를 반환한다."""
        Article = apps.get_model("articles", "Article")

        # 일별 콘텐츠 (전체 합산 행)
        content_qs = DailyContentStats.objects.filter(
            stat_date__range=(from_date, to_date),
            category__isnull=True,
        ).order_by("stat_date")

        content_map = {s.stat_date: s for s in content_qs}

        daily = []
        current = from_date
        while current <= to_date:
            c = content_map.get(current)
            daily.append({
                "date": current,
                "articles_collected": c.articles_collected if c else 0,
                "articles_read": c.articles_read if c else 0,
                "articles_liked": c.articles_liked if c else 0,
            })
            current += datetime.timedelta(days=1)

        # 카테고리 분포 (기간 내 합산)
        cat_qs = (
            DailyContentStats.objects.filter(
                stat_date__range=(from_date, to_date),
                category__isnull=False,
            )
            .values("category__name")
            .annotate(total=Sum("articles_collected"))
            .order_by("-total")
        )

        total_collected = sum(row["total"] for row in cat_qs) or 1
        category_distribution = [
            {
                "category": row["category__name"],
                "count": row["total"],
                "ratio": round(row["total"] / total_collected * 100, 1),
            }
            for row in cat_qs
        ]

        # 인기 기사 Top 10 (기간 내 조회수+좋아요 기준)
        top_articles = list(
            Article.objects.filter(
                created_at__date__range=(from_date, to_date),
                deleted_at__isnull=True,
            )
            .select_related("category")
            .order_by("-view_count", "-like_count")[:10]
            .values("id", "title", "category__name", "view_count", "like_count")
        )

        top_articles_formatted = [
            {
                "id": a["id"],
                "title": a["title"],
                "category": a["category__name"],
                "view_count": a["view_count"],
                "like_count": a["like_count"],
            }
            for a in top_articles
        ]

        return {
            "daily": daily,
            "category_distribution": category_distribution,
            "top_articles": top_articles_formatted,
        }

    # ============================================================
    # System
    # ============================================================

    @staticmethod
    def get_system_status() -> dict:
        """DB/ES 상태 + 시스템 카운트를 반환한다."""
        User = apps.get_model("accounts", "User")
        Article = apps.get_model("articles", "Article")
        Category = apps.get_model("articles", "Category")
        ChatSession = apps.get_model("chat", "ChatSession")

        # DB 상태
        db_status = AdminStatsService._check_db()

        # ES 상태
        es_status = AdminStatsService._check_es()

        # 시스템 카운트
        counts = {
            "total_users": User.objects.count(),
            "total_articles": Article.objects.filter(
                deleted_at__isnull=True,
            ).count(),
            "total_categories": Category.objects.filter(
                is_active=True,
            ).count(),
            "total_chat_sessions": ChatSession.objects.filter(
                deleted_at__isnull=True,
            ).count(),
        }

        return {
            "database": db_status,
            "elasticsearch": es_status,
            "counts": counts,
        }

    @staticmethod
    def _check_db() -> dict:
        """데이터베이스 연결 상태를 확인한다."""
        try:
            start = time.monotonic()
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
            latency = round((time.monotonic() - start) * 1000, 1)
            return {"status": "up", "latency_ms": latency}
        except Exception:
            return {"status": "down", "latency_ms": None}

    @staticmethod
    def _check_es() -> dict:
        """Elasticsearch 연결 상태를 확인한다."""
        try:
            from django.conf import settings
            from elasticsearch import Elasticsearch

            es_url = getattr(settings, "ES_URL", "http://localhost:9200")
            es = Elasticsearch(es_url)
            start = time.monotonic()
            es.ping()
            latency = round((time.monotonic() - start) * 1000, 1)
            return {"status": "up", "latency_ms": latency}
        except Exception:
            return {"status": "down", "latency_ms": None}
