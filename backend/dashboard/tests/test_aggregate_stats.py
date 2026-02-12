"""aggregate_stats 관리 커맨드 테스트

멱등성, 정확성, dry-run, range 옵션을 검증한다.
"""

import datetime
from decimal import Decimal
from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from accounts.factories import UserFactory
from articles.factories import (
    ArticleFactory,
    CategoryFactory,
    ReadInteractionFactory,
    LikeInteractionFactory,
)
from chat.models import ChatMessage, ChatSession
from dashboard.models import (
    DailyContentStats,
    DailyPlatformStats,
    DailyUserActivityStats,
)


class AggregateStatsCommandTest(TestCase):
    """aggregate_stats 커맨드 테스트"""

    def setUp(self):
        self.target_date = datetime.date(2026, 2, 10)
        self.yesterday_str = self.target_date.strftime("%Y-%m-%d")

        # 카테고리
        self.cat_economy = CategoryFactory(code="economy", name="경제")
        self.cat_tech = CategoryFactory(code="tech", name="기술")

        # 사용자 3명 (date_joined 설정)
        self.user1 = UserFactory()
        self.user2 = UserFactory()
        self.user3 = UserFactory()

        # user1, user2는 target_date에 가입한 것으로 설정
        from accounts.models import User
        User.objects.filter(id=self.user1.id).update(
            date_joined=timezone.make_aware(
                datetime.datetime(2026, 2, 10, 9, 0, 0),
            )
        )
        User.objects.filter(id=self.user2.id).update(
            date_joined=timezone.make_aware(
                datetime.datetime(2026, 2, 10, 10, 0, 0),
            )
        )
        # user3는 전날 가입
        User.objects.filter(id=self.user3.id).update(
            date_joined=timezone.make_aware(
                datetime.datetime(2026, 2, 9, 15, 0, 0),
            )
        )

        # 기사 생성 (target_date에 수집)
        self.articles = []
        for i in range(5):
            cat = self.cat_economy if i < 3 else self.cat_tech
            a = ArticleFactory(category=cat)
            # created_at을 target_date로 설정
            from articles.models import Article
            Article.objects.filter(id=a.id).update(
                created_at=timezone.make_aware(
                    datetime.datetime(2026, 2, 10, 8 + i, 0, 0),
                )
            )
            self.articles.append(a)

        # 상호작용 (target_date에 발생)
        # user1: 3개 읽기, 1개 좋아요 (경제)
        for a in self.articles[:3]:
            ri = ReadInteractionFactory(user=self.user1, article=a)
            from articles.models import UserArticleInteraction
            UserArticleInteraction.objects.filter(id=ri.id).update(
                interaction_date=timezone.make_aware(
                    datetime.datetime(2026, 2, 10, 12, 0, 0),
                )
            )
        li = LikeInteractionFactory(user=self.user1, article=self.articles[0])
        from articles.models import UserArticleInteraction
        UserArticleInteraction.objects.filter(id=li.id).update(
            interaction_date=timezone.make_aware(
                datetime.datetime(2026, 2, 10, 12, 30, 0),
            )
        )

        # user2: 2개 읽기 (기술)
        for a in self.articles[3:5]:
            ri = ReadInteractionFactory(user=self.user2, article=a)
            UserArticleInteraction.objects.filter(id=ri.id).update(
                interaction_date=timezone.make_aware(
                    datetime.datetime(2026, 2, 10, 14, 0, 0),
                )
            )

        # 채팅 세션 (target_date)
        self.session1 = ChatSession.objects.create(
            user=self.user1, title="세션1",
        )
        ChatSession.objects.filter(id=self.session1.id).update(
            created_at=timezone.make_aware(
                datetime.datetime(2026, 2, 10, 15, 0, 0),
            )
        )
        # 메시지 3개
        for i in range(3):
            msg = ChatMessage.objects.create(
                session=self.session1, role="user", content=f"메시지{i}",
            )
            ChatMessage.objects.filter(id=msg.id).update(
                created_at=timezone.make_aware(
                    datetime.datetime(2026, 2, 10, 15, i + 1, 0),
                )
            )

    def _call(self, **kwargs):
        """커맨드 호출 헬퍼"""
        out = StringIO()
        call_command("aggregate_stats", stdout=out, **kwargs)
        return out.getvalue()

    # ── 플랫폼 통계 ──

    def test_플랫폼_통계_정확성(self):
        """DAU, 신규가입, 기사수집, 읽기/좋아요, 채팅 지표가 정확하다."""
        self._call(date=self.yesterday_str)

        stat = DailyPlatformStats.objects.get(stat_date=self.target_date)
        # DAU: user1 + user2 = 2
        self.assertEqual(stat.dau, 2)
        # 신규 가입: user1 + user2 = 2
        self.assertEqual(stat.new_users, 2)
        # 누적 사용자: user1 + user2 + user3 = 3
        self.assertEqual(stat.total_users, 3)
        # 수집 기사: 5
        self.assertEqual(stat.articles_collected, 5)
        # 읽기: 3(user1) + 2(user2) = 5
        self.assertEqual(stat.total_reads, 5)
        # 좋아요: 1(user1)
        self.assertEqual(stat.total_likes, 1)
        # 채팅 세션: 1
        self.assertEqual(stat.total_chat_sessions, 1)
        # 채팅 메시지: 3
        self.assertEqual(stat.total_chat_messages, 3)

    def test_사용자_활동_통계_정확성(self):
        """참여 사용자 수와 평균 지표가 정확하다."""
        self._call(date=self.yesterday_str)

        stat = DailyUserActivityStats.objects.get(stat_date=self.target_date)
        # active_readers: user1, user2
        self.assertEqual(stat.active_readers, 2)
        # active_likers: user1
        self.assertEqual(stat.active_likers, 1)
        # active_chatters: user1
        self.assertEqual(stat.active_chatters, 1)
        # avg_reads: 5 / 2 = 2.5
        self.assertEqual(stat.avg_reads_per_user, Decimal("2.50"))
        # avg_likes: 1 / 1 = 1.0
        self.assertEqual(stat.avg_likes_per_user, Decimal("1.00"))
        # avg_msgs: 3 / 1 = 3.0
        self.assertEqual(stat.avg_messages_per_session, Decimal("3.00"))

    def test_콘텐츠_통계_전체_합산(self):
        """category=None 전체 합산 행이 생성된다."""
        self._call(date=self.yesterday_str)

        stat = DailyContentStats.objects.get(
            stat_date=self.target_date, category=None,
        )
        # 수집 기사: 5
        self.assertEqual(stat.articles_collected, 5)
        # 읽힌 기사(distinct): articles[0,1,2,3,4] = 5개
        self.assertEqual(stat.articles_read, 5)
        # 좋아요된 기사: 1
        self.assertEqual(stat.articles_liked, 1)

    def test_콘텐츠_통계_카테고리별(self):
        """카테고리별 DailyContentStats가 생성된다."""
        self._call(date=self.yesterday_str)

        economy = DailyContentStats.objects.get(
            stat_date=self.target_date, category=self.cat_economy,
        )
        self.assertEqual(economy.articles_collected, 3)
        self.assertEqual(economy.articles_read, 3)

        tech = DailyContentStats.objects.get(
            stat_date=self.target_date, category=self.cat_tech,
        )
        self.assertEqual(tech.articles_collected, 2)
        self.assertEqual(tech.articles_read, 2)

    # ── 멱등성 ──

    def test_멱등성_재실행(self):
        """동일 날짜를 2회 실행해도 레코드 1건만 유지된다."""
        self._call(date=self.yesterday_str)
        self._call(date=self.yesterday_str)

        self.assertEqual(
            DailyPlatformStats.objects.filter(stat_date=self.target_date).count(),
            1,
        )
        self.assertEqual(
            DailyUserActivityStats.objects.filter(stat_date=self.target_date).count(),
            1,
        )

    # ── dry-run ──

    def test_dry_run_저장_안함(self):
        """--dry-run 시 DB에 저장하지 않는다."""
        output = self._call(date=self.yesterday_str, dry_run=True)

        self.assertIn("DRY-RUN", output)
        self.assertEqual(DailyPlatformStats.objects.count(), 0)
        self.assertEqual(DailyUserActivityStats.objects.count(), 0)
        self.assertEqual(DailyContentStats.objects.count(), 0)

    # ── range 옵션 ──

    def test_range_옵션으로_여러일_집계(self):
        """--range N으로 N일 집계한다."""
        self._call(date=self.yesterday_str, range=3)

        # 2/8, 2/9, 2/10 = 3일
        self.assertEqual(DailyPlatformStats.objects.count(), 3)

    # ── 기본값 (어제) ──

    def test_기본값_어제_집계(self):
        """date 미지정 시 어제 날짜로 집계한다."""
        output = self._call()
        yesterday = (timezone.now() - datetime.timedelta(days=1)).date()
        self.assertTrue(
            DailyPlatformStats.objects.filter(stat_date=yesterday).exists()
        )

    # ── 데이터 없는 날짜 ──

    def test_데이터_없는_날짜_기본값_0(self):
        """활동이 없는 날짜도 기본값 0으로 집계된다."""
        self._call(date="2026-01-01")

        stat = DailyPlatformStats.objects.get(
            stat_date=datetime.date(2026, 1, 1),
        )
        self.assertEqual(stat.dau, 0)
        self.assertEqual(stat.total_reads, 0)

    # ── 잘못된 날짜 ──

    def test_잘못된_날짜_형식(self):
        """잘못된 날짜 형식 시 에러 메시지를 출력한다."""
        out = StringIO()
        err = StringIO()
        call_command("aggregate_stats", date="not-a-date", stdout=out, stderr=err)
        self.assertIn("날짜 형식", err.getvalue())

    # ── 멱등성 값 갱신 ──

    def test_멱등성_값_갱신(self):
        """재실행 시 최신 값으로 갱신된다."""
        self._call(date=self.yesterday_str)

        # 추가 상호작용 생성
        extra = ReadInteractionFactory(user=self.user3, article=self.articles[0])
        from articles.models import UserArticleInteraction
        UserArticleInteraction.objects.filter(id=extra.id).update(
            interaction_date=timezone.make_aware(
                datetime.datetime(2026, 2, 10, 16, 0, 0),
            )
        )

        self._call(date=self.yesterday_str)

        stat = DailyPlatformStats.objects.get(stat_date=self.target_date)
        # reads: 5(기존) + 1(추가) = 6
        self.assertEqual(stat.total_reads, 6)
        # DAU: user1, user2, user3 = 3
        self.assertEqual(stat.dau, 3)
