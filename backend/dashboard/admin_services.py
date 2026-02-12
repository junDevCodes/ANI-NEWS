"""관리자 통계 서비스 계층

사전집계 데이터 조회 + 당일 실시간 보완 + 변동률 계산을 담당한다.
"""

import datetime
import logging
import time

from django.apps import apps
from django.db import connection
from django.db.models import Count, Sum
from django.db.models.functions import ExtractHour, TruncDate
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
    # Users (시간별 — period=1d)
    # ============================================================

    @staticmethod
    def get_user_stats_hourly(target_date) -> dict:
        """단일 날짜의 시간별(0~23시) 사용자 활동 통계를 반환한다.

        ExtractHour로 정수(0~23) 키를 사용하여 timezone 불일치를 방지한다.
        """
        UserArticleInteraction = apps.get_model("articles", "UserArticleInteraction")
        User = apps.get_model("accounts", "User")
        ChatMessage = apps.get_model("chat", "ChatMessage")

        date_filter = {"interaction_date__date": target_date}

        # 시간별 DAU (활성 사용자) — 정수 키
        dau_rows = dict(
            UserArticleInteraction.objects.filter(**date_filter)
            .annotate(h=ExtractHour("interaction_date"))
            .values("h")
            .annotate(count=Count("user_id", distinct=True))
            .values_list("h", "count")
        )

        # 시간별 신규 가입
        new_rows = dict(
            User.objects.filter(date_joined__date=target_date)
            .annotate(h=ExtractHour("date_joined"))
            .values("h")
            .annotate(count=Count("id"))
            .values_list("h", "count")
        )

        # 시간별 읽기 참여 사용자
        reader_rows = dict(
            UserArticleInteraction.objects.filter(
                **date_filter, interaction_type="read",
            )
            .annotate(h=ExtractHour("interaction_date"))
            .values("h")
            .annotate(count=Count("user_id", distinct=True))
            .values_list("h", "count")
        )

        # 시간별 좋아요 참여 사용자
        liker_rows = dict(
            UserArticleInteraction.objects.filter(
                **date_filter, interaction_type="like",
            )
            .annotate(h=ExtractHour("interaction_date"))
            .values("h")
            .annotate(count=Count("user_id", distinct=True))
            .values_list("h", "count")
        )

        # 시간별 채팅 참여 사용자
        chatter_rows = dict(
            ChatMessage.objects.filter(
                created_at__date=target_date, role="user",
            )
            .annotate(h=ExtractHour("created_at"))
            .values("h")
            .annotate(count=Count("session__user_id", distinct=True))
            .values_list("h", "count")
        )

        # 24시간 슬롯 생성
        daily = []
        total_new = 0
        peak_dau = 0
        dau_sum = 0

        for h in range(24):
            dau_val = dau_rows.get(h, 0)
            new_val = new_rows.get(h, 0)

            daily.append({
                "date": target_date,
                "label": f"{h}시",
                "dau": dau_val,
                "new_users": new_val,
                "active_readers": reader_rows.get(h, 0),
                "active_likers": liker_rows.get(h, 0),
                "active_chatters": chatter_rows.get(h, 0),
            })

            total_new += new_val
            dau_sum += dau_val
            if dau_val > peak_dau:
                peak_dau = dau_val

        avg_dau = round(dau_sum / 24, 1)

        return {
            "granularity": "hourly",
            "daily": daily,
            "summary": {
                "avg_dau": avg_dau,
                "total_new_users": total_new,
                "peak_dau": peak_dau,
                "peak_date": target_date,
            },
        }

    # ============================================================
    # Users (일별 — period>=2d)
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

        # 실시간 fallback 맵 (사전집계가 빠진 날짜가 있을 때만 쿼리)
        _rt_platform_map = None
        _rt_activity_map = None

        def _get_rt_platform():
            nonlocal _rt_platform_map
            if _rt_platform_map is None:
                _rt_platform_map = AdminStatsService._compute_realtime_platform_map(
                    from_date, to_date,
                )
            return _rt_platform_map

        def _get_rt_activity():
            nonlocal _rt_activity_map
            if _rt_activity_map is None:
                _rt_activity_map = AdminStatsService._compute_realtime_user_activity_map(
                    from_date, to_date,
                )
            return _rt_activity_map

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
            rt_platform = _get_rt_platform().get(current, {}) if not p else {}
            rt_activity = _get_rt_activity().get(current, {}) if not a else {}

            if p:
                dau_val = p.dau
                new_val = p.new_users
            else:
                dau_val = int(rt_platform.get("dau", 0))
                new_val = int(rt_platform.get("new_users", 0))

            daily.append({
                "date": current,
                "dau": dau_val,
                "new_users": new_val,
                "active_readers": (
                    a.active_readers if a else int(rt_activity.get("active_readers", 0))
                ),
                "active_likers": (
                    a.active_likers if a else int(rt_activity.get("active_likers", 0))
                ),
                "active_chatters": (
                    a.active_chatters if a else int(rt_activity.get("active_chatters", 0))
                ),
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
            "granularity": "daily",
            "daily": daily,
            "summary": {
                "avg_dau": avg_dau,
                "total_new_users": total_new,
                "peak_dau": peak_dau,
                "peak_date": peak_date,
            },
        }

    @staticmethod
    def _compute_realtime_platform_map(from_date, to_date) -> dict:
        """기간 내 플랫폼 지표를 원천 테이블에서 날짜별로 집계한다."""
        User = apps.get_model("accounts", "User")
        Article = apps.get_model("articles", "Article")
        UserArticleInteraction = apps.get_model("articles", "UserArticleInteraction")
        ChatSession = apps.get_model("chat", "ChatSession")

        result = {}

        def ensure(day):
            return result.setdefault(
                day,
                {
                    "dau": 0,
                    "new_users": 0,
                    "articles_collected": 0,
                    "total_reads": 0,
                    "total_likes": 0,
                    "total_chat_sessions": 0,
                },
            )

        dau_rows = (
            UserArticleInteraction.objects.filter(
                interaction_date__date__range=(from_date, to_date)
            )
            .annotate(day=TruncDate("interaction_date"))
            .values("day")
            .annotate(count=Count("user_id", distinct=True))
        )
        for row in dau_rows:
            ensure(row["day"])["dau"] = int(row["count"])

        new_user_rows = (
            User.objects.filter(date_joined__date__range=(from_date, to_date))
            .annotate(day=TruncDate("date_joined"))
            .values("day")
            .annotate(count=Count("id"))
        )
        for row in new_user_rows:
            ensure(row["day"])["new_users"] = int(row["count"])

        collected_rows = (
            Article.objects.filter(
                created_at__date__range=(from_date, to_date),
            )
            .annotate(day=TruncDate("created_at"))
            .values("day")
            .annotate(count=Count("id"))
        )
        for row in collected_rows:
            ensure(row["day"])["articles_collected"] = int(row["count"])

        read_rows = (
            UserArticleInteraction.objects.filter(
                interaction_date__date__range=(from_date, to_date),
                interaction_type="read",
            )
            .annotate(day=TruncDate("interaction_date"))
            .values("day")
            .annotate(count=Count("id"))
        )
        for row in read_rows:
            ensure(row["day"])["total_reads"] = int(row["count"])

        like_rows = (
            UserArticleInteraction.objects.filter(
                interaction_date__date__range=(from_date, to_date),
                interaction_type="like",
            )
            .annotate(day=TruncDate("interaction_date"))
            .values("day")
            .annotate(count=Count("id"))
        )
        for row in like_rows:
            ensure(row["day"])["total_likes"] = int(row["count"])

        chat_rows = (
            ChatSession.objects.filter(created_at__date__range=(from_date, to_date))
            .annotate(day=TruncDate("created_at"))
            .values("day")
            .annotate(count=Count("id"))
        )
        for row in chat_rows:
            ensure(row["day"])["total_chat_sessions"] = int(row["count"])

        return result

    @staticmethod
    def _compute_realtime_user_activity_map(from_date, to_date) -> dict:
        """기간 내 사용자 활동 지표를 원천 테이블에서 날짜별로 집계한다."""
        UserArticleInteraction = apps.get_model("articles", "UserArticleInteraction")
        ChatMessage = apps.get_model("chat", "ChatMessage")

        result = {}

        def ensure(day):
            return result.setdefault(
                day,
                {
                    "active_readers": 0,
                    "active_likers": 0,
                    "active_chatters": 0,
                },
            )

        reader_rows = (
            UserArticleInteraction.objects.filter(
                interaction_date__date__range=(from_date, to_date),
                interaction_type="read",
            )
            .annotate(day=TruncDate("interaction_date"))
            .values("day")
            .annotate(count=Count("user_id", distinct=True))
        )
        for row in reader_rows:
            ensure(row["day"])["active_readers"] = int(row["count"])

        liker_rows = (
            UserArticleInteraction.objects.filter(
                interaction_date__date__range=(from_date, to_date),
                interaction_type="like",
            )
            .annotate(day=TruncDate("interaction_date"))
            .values("day")
            .annotate(count=Count("user_id", distinct=True))
        )
        for row in liker_rows:
            ensure(row["day"])["active_likers"] = int(row["count"])

        chatter_rows = (
            ChatMessage.objects.filter(
                created_at__date__range=(from_date, to_date),
                role="user",
            )
            .annotate(day=TruncDate("created_at"))
            .values("day")
            .annotate(count=Count("session__user_id", distinct=True))
        )
        for row in chatter_rows:
            ensure(row["day"])["active_chatters"] = int(row["count"])

        return result

    # ============================================================
    # Content (시간별 — period=1d)
    # ============================================================

    @staticmethod
    def get_content_stats_hourly(target_date) -> dict:
        """단일 날짜의 시간별(0~23시) 콘텐츠 통계를 반환한다.

        ExtractHour로 정수(0~23) 키를 사용하여 timezone 불일치를 방지한다.
        """
        Article = apps.get_model("articles", "Article")
        UserArticleInteraction = apps.get_model("articles", "UserArticleInteraction")

        # 시간별 수집 기사 — 정수 키
        collected_rows = dict(
            Article.objects.filter(
                created_at__date=target_date, deleted_at__isnull=True,
            )
            .annotate(h=ExtractHour("created_at"))
            .values("h")
            .annotate(count=Count("id"))
            .values_list("h", "count")
        )

        # 시간별 읽힌 기사 (distinct article) — 정수 키
        read_rows = dict(
            UserArticleInteraction.objects.filter(
                interaction_date__date=target_date, interaction_type="read",
            )
            .annotate(h=ExtractHour("interaction_date"))
            .values("h")
            .annotate(count=Count("article_id", distinct=True))
            .values_list("h", "count")
        )

        # 시간별 좋아요 기사 (distinct article) — 정수 키
        liked_rows = dict(
            UserArticleInteraction.objects.filter(
                interaction_date__date=target_date, interaction_type="like",
            )
            .annotate(h=ExtractHour("interaction_date"))
            .values("h")
            .annotate(count=Count("article_id", distinct=True))
            .values_list("h", "count")
        )

        # 24시간 슬롯 생성 — 정수 키로 조회
        daily = []
        for h in range(24):
            daily.append({
                "date": target_date,
                "label": f"{h}시",
                "articles_collected": collected_rows.get(h, 0),
                "articles_read": read_rows.get(h, 0),
                "articles_liked": liked_rows.get(h, 0),
            })

        # 카테고리 분포 + 인기 기사 (일별과 동일 로직)
        cat_qs = (
            DailyContentStats.objects.filter(
                stat_date=target_date, category__isnull=False,
            )
            .values("category__name")
            .annotate(total=Sum("articles_collected"))
            .order_by("-total")
        )

        cat_rows = list(cat_qs)
        if cat_rows:
            total_collected = sum(row["total"] for row in cat_rows) or 1
            category_distribution = [
                {
                    "category": row["category__name"],
                    "count": row["total"],
                    "ratio": round(row["total"] / total_collected * 100, 1),
                }
                for row in cat_rows
            ]
        else:
            category_distribution = AdminStatsService._compute_realtime_category_distribution(
                target_date, target_date,
            )

        top_articles = list(
            Article.objects.filter(
                created_at__date=target_date, deleted_at__isnull=True,
            )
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
            "granularity": "hourly",
            "daily": daily,
            "category_distribution": category_distribution,
            "top_articles": top_articles_formatted,
        }

    # ============================================================
    # Content (일별 — period>=2d)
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

        # 실시간 fallback 맵 (사전집계가 빠진 날짜가 있을 때만 쿼리)
        _rt_content_map = None

        def _get_rt_content():
            nonlocal _rt_content_map
            if _rt_content_map is None:
                _rt_content_map = AdminStatsService._compute_realtime_content_daily_map(
                    from_date, to_date,
                )
            return _rt_content_map

        daily = []
        current = from_date
        while current <= to_date:
            c = content_map.get(current)
            rt = _get_rt_content().get(current, {}) if not c else {}
            daily.append({
                "date": current,
                "articles_collected": (
                    c.articles_collected if c else int(rt.get("articles_collected", 0))
                ),
                "articles_read": (
                    c.articles_read if c else int(rt.get("articles_read", 0))
                ),
                "articles_liked": (
                    c.articles_liked if c else int(rt.get("articles_liked", 0))
                ),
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

        cat_rows = list(cat_qs)
        if cat_rows:
            total_collected = sum(row["total"] for row in cat_rows) or 1
            category_distribution = [
                {
                    "category": row["category__name"],
                    "count": row["total"],
                    "ratio": round(row["total"] / total_collected * 100, 1),
                }
                for row in cat_rows
            ]
        else:
            category_distribution = AdminStatsService._compute_realtime_category_distribution(
                from_date,
                to_date,
            )

        # 인기 기사 Top 10 (기간 내 조회수+좋아요 기준)
        top_articles = list(
            Article.objects.filter(
                created_at__date__range=(from_date, to_date),
                deleted_at__isnull=True,
            )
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
            "granularity": "daily",
            "daily": daily,
            "category_distribution": category_distribution,
            "top_articles": top_articles_formatted,
        }

    @staticmethod
    def _compute_realtime_content_daily_map(from_date, to_date) -> dict:
        """기간 내 콘텐츠 지표를 원천 테이블에서 날짜별로 집계한다."""
        Article = apps.get_model("articles", "Article")
        UserArticleInteraction = apps.get_model("articles", "UserArticleInteraction")

        result = {}

        def ensure(day):
            return result.setdefault(
                day,
                {
                    "articles_collected": 0,
                    "articles_read": 0,
                    "articles_liked": 0,
                },
            )

        collected_rows = (
            Article.objects.filter(
                created_at__date__range=(from_date, to_date),
                deleted_at__isnull=True,
            )
            .annotate(day=TruncDate("created_at"))
            .values("day")
            .annotate(count=Count("id"))
        )
        for row in collected_rows:
            ensure(row["day"])["articles_collected"] = int(row["count"])

        read_rows = (
            UserArticleInteraction.objects.filter(
                interaction_date__date__range=(from_date, to_date),
                interaction_type="read",
                article__deleted_at__isnull=True,
            )
            .annotate(day=TruncDate("interaction_date"))
            .values("day")
            .annotate(count=Count("article_id", distinct=True))
        )
        for row in read_rows:
            ensure(row["day"])["articles_read"] = int(row["count"])

        like_rows = (
            UserArticleInteraction.objects.filter(
                interaction_date__date__range=(from_date, to_date),
                interaction_type="like",
                article__deleted_at__isnull=True,
            )
            .annotate(day=TruncDate("interaction_date"))
            .values("day")
            .annotate(count=Count("article_id", distinct=True))
        )
        for row in like_rows:
            ensure(row["day"])["articles_liked"] = int(row["count"])

        return result

    @staticmethod
    def _compute_realtime_category_distribution(from_date, to_date) -> list:
        """기간 내 카테고리 분포를 기사 원천 테이블에서 집계한다."""
        Article = apps.get_model("articles", "Article")
        rows = list(
            Article.objects.filter(
                created_at__date__range=(from_date, to_date),
                deleted_at__isnull=True,
            )
            .values("category__name")
            .annotate(total=Count("id"))
            .order_by("-total", "category__name")
        )
        if not rows:
            return []

        total_collected = sum(row["total"] for row in rows) or 1
        return [
            {
                "category": row["category__name"] or "미분류",
                "count": int(row["total"]),
                "ratio": round(row["total"] / total_collected * 100, 1),
            }
            for row in rows
        ]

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
