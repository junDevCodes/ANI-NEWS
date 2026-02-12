"""관리자 통계 사전집계 모델 테스트

DailyPlatformStats, DailyContentStats, DailyUserActivityStats 모델의
CRUD, 제약 조건, 기본값, __str__을 검증한다.
"""

import datetime
from decimal import Decimal

from django.db import IntegrityError
from django.test import TestCase
from django.utils import timezone

from articles.factories import CategoryFactory
from dashboard.models import (
    DailyContentStats,
    DailyPlatformStats,
    DailyUserActivityStats,
)


class DailyPlatformStatsModelTest(TestCase):
    """DailyPlatformStats 모델 테스트"""

    def test_기본값으로_생성(self):
        """모든 IntegerField가 기본값 0으로 생성된다."""
        stat = DailyPlatformStats.objects.create(
            stat_date=datetime.date(2026, 2, 10),
        )
        self.assertEqual(stat.dau, 0)
        self.assertEqual(stat.new_users, 0)
        self.assertEqual(stat.total_users, 0)
        self.assertEqual(stat.articles_collected, 0)
        self.assertEqual(stat.total_articles, 0)
        self.assertEqual(stat.total_reads, 0)
        self.assertEqual(stat.total_likes, 0)
        self.assertEqual(stat.total_chat_sessions, 0)
        self.assertEqual(stat.total_chat_messages, 0)

    def test_모든_필드_명시적_생성(self):
        """모든 필드를 명시적으로 설정하여 생성한다."""
        stat = DailyPlatformStats.objects.create(
            stat_date=datetime.date(2026, 2, 11),
            dau=180,
            new_users=15,
            total_users=5000,
            articles_collected=120,
            total_articles=50000,
            total_reads=3500,
            total_likes=450,
            total_chat_sessions=80,
            total_chat_messages=320,
        )
        self.assertEqual(stat.dau, 180)
        self.assertEqual(stat.new_users, 15)
        self.assertEqual(stat.total_reads, 3500)

    def test_stat_date_unique_제약(self):
        """동일 날짜에 중복 생성하면 IntegrityError가 발생한다."""
        date = datetime.date(2026, 2, 10)
        DailyPlatformStats.objects.create(stat_date=date)
        with self.assertRaises(IntegrityError):
            DailyPlatformStats.objects.create(stat_date=date)

    def test_update_or_create_멱등성(self):
        """update_or_create로 멱등 집계가 가능하다."""
        date = datetime.date(2026, 2, 10)
        DailyPlatformStats.objects.create(stat_date=date, dau=100)
        stat, created = DailyPlatformStats.objects.update_or_create(
            stat_date=date,
            defaults={"dau": 200},
        )
        self.assertFalse(created)
        self.assertEqual(stat.dau, 200)
        self.assertEqual(DailyPlatformStats.objects.count(), 1)

    def test_str_표현(self):
        """__str__이 날짜와 DAU를 포함한다."""
        stat = DailyPlatformStats(
            stat_date=datetime.date(2026, 2, 10), dau=150,
        )
        self.assertIn("2026-02-10", str(stat))
        self.assertIn("150", str(stat))

    def test_정렬_최신순(self):
        """기본 정렬이 stat_date 역순이다."""
        DailyPlatformStats.objects.create(stat_date=datetime.date(2026, 2, 8))
        DailyPlatformStats.objects.create(stat_date=datetime.date(2026, 2, 10))
        DailyPlatformStats.objects.create(stat_date=datetime.date(2026, 2, 9))
        dates = list(
            DailyPlatformStats.objects.values_list("stat_date", flat=True)
        )
        self.assertEqual(dates[0], datetime.date(2026, 2, 10))
        self.assertEqual(dates[-1], datetime.date(2026, 2, 8))

    def test_auto_timestamps(self):
        """created_at/updated_at이 자동 설정된다."""
        stat = DailyPlatformStats.objects.create(
            stat_date=datetime.date(2026, 2, 10),
        )
        self.assertIsNotNone(stat.created_at)
        self.assertIsNotNone(stat.updated_at)


class DailyContentStatsModelTest(TestCase):
    """DailyContentStats 모델 테스트"""

    def test_기본값으로_생성(self):
        """category=None (전체 합산)으로 생성한다."""
        stat = DailyContentStats.objects.create(
            stat_date=datetime.date(2026, 2, 10),
            category=None,
        )
        self.assertEqual(stat.articles_collected, 0)
        self.assertEqual(stat.articles_read, 0)
        self.assertEqual(stat.articles_liked, 0)
        self.assertEqual(stat.total_views, 0)
        self.assertIsNone(stat.category)

    def test_카테고리_FK_연결(self):
        """카테고리 FK가 정상 연결된다."""
        cat = CategoryFactory(code="economy", name="경제")
        stat = DailyContentStats.objects.create(
            stat_date=datetime.date(2026, 2, 10),
            category=cat,
            articles_collected=50,
        )
        self.assertEqual(stat.category.code, "economy")
        self.assertEqual(stat.articles_collected, 50)

    def test_unique_together_제약(self):
        """동일 (stat_date, category) 중복 시 IntegrityError."""
        cat = CategoryFactory(code="tech")
        date = datetime.date(2026, 2, 10)
        DailyContentStats.objects.create(stat_date=date, category=cat)
        with self.assertRaises(IntegrityError):
            DailyContentStats.objects.create(stat_date=date, category=cat)

    def test_같은_날짜_다른_카테고리_허용(self):
        """같은 날짜에 다른 카테고리는 생성 가능하다."""
        date = datetime.date(2026, 2, 10)
        cat1 = CategoryFactory(code="economy")
        cat2 = CategoryFactory(code="tech")
        DailyContentStats.objects.create(stat_date=date, category=cat1)
        DailyContentStats.objects.create(stat_date=date, category=cat2)
        DailyContentStats.objects.create(stat_date=date, category=None)
        self.assertEqual(DailyContentStats.objects.filter(stat_date=date).count(), 3)

    def test_str_카테고리_있음(self):
        """카테고리가 있을 때 __str__에 카테고리명이 포함된다."""
        cat = CategoryFactory(code="economy", name="경제")
        stat = DailyContentStats(
            stat_date=datetime.date(2026, 2, 10), category=cat,
        )
        self.assertIn("경제", str(stat))

    def test_str_카테고리_없음(self):
        """카테고리가 None일 때 __str__에 '전체'가 포함된다."""
        stat = DailyContentStats(
            stat_date=datetime.date(2026, 2, 10), category=None,
        )
        self.assertIn("전체", str(stat))


class DailyUserActivityStatsModelTest(TestCase):
    """DailyUserActivityStats 모델 테스트"""

    def test_기본값으로_생성(self):
        """모든 필드가 기본값으로 생성된다."""
        stat = DailyUserActivityStats.objects.create(
            stat_date=datetime.date(2026, 2, 10),
        )
        self.assertEqual(stat.active_readers, 0)
        self.assertEqual(stat.active_likers, 0)
        self.assertEqual(stat.active_chatters, 0)
        self.assertEqual(stat.avg_reads_per_user, Decimal("0"))
        self.assertEqual(stat.avg_likes_per_user, Decimal("0"))
        self.assertEqual(stat.avg_messages_per_session, Decimal("0"))

    def test_모든_필드_명시적_생성(self):
        """Decimal 필드를 포함한 모든 필드를 명시적으로 설정한다."""
        stat = DailyUserActivityStats.objects.create(
            stat_date=datetime.date(2026, 2, 10),
            active_readers=120,
            active_likers=45,
            active_chatters=30,
            avg_reads_per_user=Decimal("5.25"),
            avg_likes_per_user=Decimal("1.50"),
            avg_messages_per_session=Decimal("4.80"),
        )
        self.assertEqual(stat.active_readers, 120)
        self.assertEqual(stat.avg_reads_per_user, Decimal("5.25"))
        self.assertEqual(stat.avg_messages_per_session, Decimal("4.80"))

    def test_stat_date_unique_제약(self):
        """동일 날짜에 중복 생성하면 IntegrityError가 발생한다."""
        date = datetime.date(2026, 2, 10)
        DailyUserActivityStats.objects.create(stat_date=date)
        with self.assertRaises(IntegrityError):
            DailyUserActivityStats.objects.create(stat_date=date)

    def test_str_표현(self):
        """__str__이 날짜와 참여 지표를 포함한다."""
        stat = DailyUserActivityStats(
            stat_date=datetime.date(2026, 2, 10),
            active_readers=120,
            active_likers=45,
        )
        result = str(stat)
        self.assertIn("2026-02-10", result)
        self.assertIn("120", result)
        self.assertIn("45", result)
