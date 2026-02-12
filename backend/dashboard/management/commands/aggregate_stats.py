"""일별 플랫폼 통계 사전집계 커맨드

사용법:
    python manage.py aggregate_stats                    # 어제 집계
    python manage.py aggregate_stats --date 2026-02-11  # 특정 날짜
    python manage.py aggregate_stats --range 7          # 최근 7일
    python manage.py aggregate_stats --dry-run          # 미리보기

멱등성: update_or_create로 동일 날짜 재실행 시 최신 값으로 갱신.
트랜잭션: 날짜별로 atomic 래핑.
"""

import datetime
import logging

from django.apps import apps
from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Avg, Count, Q
from django.utils import timezone

from dashboard.models import (
    DailyContentStats,
    DailyPlatformStats,
    DailyUserActivityStats,
)

logger = logging.getLogger("dashboard")


class Command(BaseCommand):
    help = "일별 플랫폼 통계를 사전집계합니다."

    def add_arguments(self, parser):
        parser.add_argument(
            "--date",
            type=str,
            help="집계 대상 날짜 (YYYY-MM-DD). 기본값: 어제",
        )
        parser.add_argument(
            "--range",
            type=int,
            default=1,
            help="집계 범위 (일 수). --date와 함께 사용 시 해당 날짜부터 과거 N일",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="실제 저장 없이 집계 결과만 출력",
        )

    def handle(self, *args, **options):
        # 대상 날짜 결정
        if options["date"]:
            try:
                end_date = datetime.datetime.strptime(
                    options["date"], "%Y-%m-%d"
                ).date()
            except ValueError:
                self.stderr.write(
                    self.style.ERROR("날짜 형식이 올바르지 않습니다. YYYY-MM-DD 형식을 사용하세요.")
                )
                return
        else:
            end_date = timezone.localdate() - datetime.timedelta(days=1)

        range_days = options["range"]
        dry_run = options["dry_run"]

        dates = [
            end_date - datetime.timedelta(days=i)
            for i in range(range_days - 1, -1, -1)
        ]

        if dry_run:
            self.stdout.write(self.style.WARNING("[DRY-RUN] 실제 저장하지 않습니다."))

        for target_date in dates:
            self._aggregate_date(target_date, dry_run)

        # 캐시 무효화 (dry-run이 아닌 경우만)
        if not dry_run:
            try:
                from common.cache import invalidate_admin_stats_caches
                invalidate_admin_stats_caches()
                self.stdout.write("  캐시 무효화 완료")
            except Exception as e:
                self.stdout.write(
                    self.style.WARNING(f"  캐시 무효화 실패: {e}")
                )

        self.stdout.write(
            self.style.SUCCESS(
                f"집계 완료: {len(dates)}일 ({dates[0]} ~ {dates[-1]})"
            )
        )

    def _aggregate_date(self, target_date, dry_run):
        """단일 날짜에 대해 3개 모델을 집계한다."""
        self.stdout.write(f"  집계 중: {target_date}")

        # 모델 동적 참조
        User = apps.get_model("accounts", "User")
        Article = apps.get_model("articles", "Article")
        UserArticleInteraction = apps.get_model(
            "articles", "UserArticleInteraction"
        )
        Category = apps.get_model("articles", "Category")
        ChatSession = apps.get_model("chat", "ChatSession")
        ChatMessage = apps.get_model("chat", "ChatMessage")

        # ── 1. DailyPlatformStats ──

        # DAU: 해당 날짜에 읽기 또는 좋아요 상호작용을 한 사용자 수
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

        total_users = User.objects.filter(
            date_joined__date__lte=target_date,
        ).count()

        articles_collected = Article.objects.filter(
            created_at__date=target_date,
        ).count()

        total_articles = Article.objects.filter(
            created_at__date__lte=target_date,
            deleted_at__isnull=True,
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

        total_chat_messages = ChatMessage.objects.filter(
            created_at__date=target_date,
        ).count()

        platform_data = {
            "dau": dau,
            "new_users": new_users,
            "total_users": total_users,
            "articles_collected": articles_collected,
            "total_articles": total_articles,
            "total_reads": total_reads,
            "total_likes": total_likes,
            "total_chat_sessions": total_chat_sessions,
            "total_chat_messages": total_chat_messages,
        }

        # ── 2. DailyUserActivityStats ──

        active_readers = (
            UserArticleInteraction.objects.filter(
                interaction_date__date=target_date,
                interaction_type="read",
            )
            .values("user_id")
            .distinct()
            .count()
        )

        active_likers = (
            UserArticleInteraction.objects.filter(
                interaction_date__date=target_date,
                interaction_type="like",
            )
            .values("user_id")
            .distinct()
            .count()
        )

        active_chatters = (
            ChatMessage.objects.filter(
                created_at__date=target_date,
                role="user",
            )
            .values("session__user_id")
            .distinct()
            .count()
        )

        avg_reads = total_reads / active_readers if active_readers else 0
        avg_likes = total_likes / active_likers if active_likers else 0

        # 세션당 평균 메시지
        if total_chat_sessions > 0:
            avg_msgs = total_chat_messages / total_chat_sessions
        else:
            avg_msgs = 0

        user_activity_data = {
            "active_readers": active_readers,
            "active_likers": active_likers,
            "active_chatters": active_chatters,
            "avg_reads_per_user": round(avg_reads, 2),
            "avg_likes_per_user": round(avg_likes, 2),
            "avg_messages_per_session": round(avg_msgs, 2),
        }

        # ── 3. DailyContentStats (카테고리별 + 전체) ──

        # 전체 합산 (category=None)
        all_content_data = self._compute_content_stats(
            target_date, UserArticleInteraction, Article, category_id=None,
        )

        # 카테고리별
        categories = Category.objects.filter(is_active=True)
        per_category = []
        for cat in categories:
            data = self._compute_content_stats(
                target_date, UserArticleInteraction, Article, category_id=cat.id,
            )
            per_category.append((cat, data))

        # ── 출력 ──

        self.stdout.write(f"    플랫폼: {platform_data}")
        self.stdout.write(f"    사용자: {user_activity_data}")
        self.stdout.write(f"    콘텐츠(전체): {all_content_data}")

        if dry_run:
            return

        # ── 저장 (트랜잭션) ──

        with transaction.atomic():
            DailyPlatformStats.objects.update_or_create(
                stat_date=target_date,
                defaults=platform_data,
            )

            DailyUserActivityStats.objects.update_or_create(
                stat_date=target_date,
                defaults=user_activity_data,
            )

            # 전체 합산
            DailyContentStats.objects.update_or_create(
                stat_date=target_date,
                category=None,
                defaults=all_content_data,
            )

            # 카테고리별
            for cat, data in per_category:
                DailyContentStats.objects.update_or_create(
                    stat_date=target_date,
                    category=cat,
                    defaults=data,
                )

    def _compute_content_stats(
        self, target_date, UserArticleInteraction, Article, category_id=None,
    ):
        """특정 카테고리(또는 전체)의 콘텐츠 통계를 계산한다."""
        cat_filter = Q()
        if category_id is not None:
            cat_filter = Q(category_id=category_id)

        articles_collected = Article.objects.filter(
            cat_filter,
            created_at__date=target_date,
        ).count()

        # 해당 날짜에 읽힌 기사 수 (distinct article)
        interaction_cat_filter = Q()
        if category_id is not None:
            interaction_cat_filter = Q(article__category_id=category_id)

        articles_read = (
            UserArticleInteraction.objects.filter(
                interaction_cat_filter,
                interaction_date__date=target_date,
                interaction_type="read",
            )
            .values("article_id")
            .distinct()
            .count()
        )

        articles_liked = (
            UserArticleInteraction.objects.filter(
                interaction_cat_filter,
                interaction_date__date=target_date,
                interaction_type="like",
            )
            .values("article_id")
            .distinct()
            .count()
        )

        # 총 조회수 (읽기 상호작용 횟수)
        total_views = UserArticleInteraction.objects.filter(
            interaction_cat_filter,
            interaction_date__date=target_date,
            interaction_type="read",
        ).count()

        return {
            "articles_collected": articles_collected,
            "articles_read": articles_read,
            "articles_liked": articles_liked,
            "total_views": total_views,
        }
