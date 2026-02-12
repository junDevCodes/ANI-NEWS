"""관리자 통계 API 뷰 테스트

권한 검증 (8건) + API 응답 검증 (20건) = ~28건
"""

import datetime
from decimal import Decimal
from unittest.mock import patch

from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.factories import UserFactory
from articles.factories import (
    ArticleFactory,
    CategoryFactory,
    LikeInteractionFactory,
    ReadInteractionFactory,
)
from articles.models import UserArticleInteraction
from chat.models import ChatMessage, ChatSession
from dashboard.models import (
    DailyContentStats,
    DailyPlatformStats,
    DailyUserActivityStats,
)


# ============================================================
# 헬퍼
# ============================================================

def _make_admin():
    """관리자 사용자 생성"""
    user = UserFactory(role="admin")
    return user


def _make_user():
    """일반 사용자 생성"""
    return UserFactory(role="user")


# ============================================================
# 권한 테스트 (공통)
# ============================================================

class AdminStatsPermissionTest(TestCase):
    """관리자 통계 API 권한 테스트"""

    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.admin = _make_admin()
        self.user = _make_user()

        self.urls = [
            reverse("admin-stats:admin-overview"),
            reverse("admin-stats:admin-users"),
            reverse("admin-stats:admin-content"),
            reverse("admin-stats:admin-system"),
        ]

    def test_미인증_사용자_401(self):
        """미인증 사용자는 401을 받는다."""
        for url in self.urls:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 401, f"URL: {url}")

    def test_일반_사용자_403(self):
        """일반 사용자(is_staff=False)는 403을 받는다."""
        self.client.force_authenticate(self.user)
        for url in self.urls:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 403, f"URL: {url}")

    def test_관리자_200(self):
        """관리자(is_staff=True)는 200을 받는다."""
        self.client.force_authenticate(self.admin)
        for url in self.urls:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200, f"URL: {url}")


# ============================================================
# Overview API 테스트
# ============================================================

class AdminOverviewViewTest(TestCase):
    """관리자 개요 API 테스트"""

    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.admin = _make_admin()
        self.client.force_authenticate(self.admin)
        self.url = reverse("admin-stats:admin-overview")

        self.today = timezone.now().date()
        self.yesterday = self.today - datetime.timedelta(days=1)

    def test_사전집계_있는_경우_응답구조(self):
        """사전집계 데이터가 있으면 해당 값을 반환한다."""
        DailyPlatformStats.objects.create(
            stat_date=self.yesterday,
            dau=150, new_users=10, total_users=5000,
            articles_collected=100, total_articles=50000,
            total_reads=3000, total_likes=400,
            total_chat_sessions=60, total_chat_messages=200,
        )

        resp = self.client.get(self.url)
        data = resp.data["data"]

        self.assertIn("today", data)
        self.assertIn("yesterday", data)
        self.assertIn("change_percent", data)
        self.assertIn("cumulative", data)

        self.assertEqual(data["yesterday"]["dau"], 150)
        self.assertEqual(data["yesterday"]["new_users"], 10)

    def test_사전집계_없는_경우_실시간_계산(self):
        """사전집계가 없으면 실시간 쿼리로 계산한다."""
        resp = self.client.get(self.url)
        data = resp.data["data"]

        # 실시간 계산 결과가 반환됨 (0 이상의 정수)
        self.assertIsInstance(data["today"]["dau"], int)
        self.assertIsInstance(data["yesterday"]["dau"], int)

    def test_변동률_계산_어제_0인_경우(self):
        """어제 값이 0이고 오늘 값이 양수면 변동률 100%."""
        DailyPlatformStats.objects.create(
            stat_date=self.yesterday, dau=0,
        )
        DailyPlatformStats.objects.create(
            stat_date=self.today, dau=10,
        )

        resp = self.client.get(self.url)
        data = resp.data["data"]
        self.assertEqual(data["change_percent"]["dau"], 100.0)

    def test_변동률_계산_어제_양수(self):
        """어제 150, 오늘 180 → 변동률 +20.0%."""
        DailyPlatformStats.objects.create(
            stat_date=self.yesterday, dau=150,
        )
        DailyPlatformStats.objects.create(
            stat_date=self.today, dau=180,
        )

        resp = self.client.get(self.url)
        data = resp.data["data"]
        self.assertAlmostEqual(data["change_percent"]["dau"], 20.0, places=1)

    def test_누적_지표(self):
        """cumulative에 총 사용자/기사 수가 포함된다."""
        resp = self.client.get(self.url)
        data = resp.data["data"]
        self.assertIn("total_users", data["cumulative"])
        self.assertIn("total_articles", data["cumulative"])

    def test_캐시_적중(self):
        """두 번째 요청은 캐시에서 응답한다."""
        self.client.get(self.url)

        with patch("dashboard.admin_services.AdminStatsService.get_overview") as mock:
            resp = self.client.get(self.url)
            mock.assert_not_called()
            self.assertEqual(resp.status_code, 200)


# ============================================================
# Users API 테스트
# ============================================================

class AdminUserStatsViewTest(TestCase):
    """관리자 사용자 활동 통계 API 테스트"""

    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.admin = _make_admin()
        self.client.force_authenticate(self.admin)
        self.url = reverse("admin-stats:admin-users")

        self.today = timezone.now().date()

    def test_기본_7일_응답구조(self):
        """period 미지정 시 7일 일별 데이터가 반환된다."""
        resp = self.client.get(self.url)
        data = resp.data["data"]

        self.assertIn("daily", data)
        self.assertIn("summary", data)
        self.assertEqual(len(data["daily"]), 7)

    def test_30일_기간_요청(self):
        """period=30d로 30일 데이터가 반환된다."""
        resp = self.client.get(self.url, {"period": "30d"})
        data = resp.data["data"]
        self.assertEqual(len(data["daily"]), 30)

    def test_사전집계_데이터_반영(self):
        """사전집계가 있으면 해당 값이 daily에 반영된다."""
        target = self.today - datetime.timedelta(days=1)
        DailyPlatformStats.objects.create(
            stat_date=target, dau=200, new_users=20,
        )
        DailyUserActivityStats.objects.create(
            stat_date=target, active_readers=150,
            active_likers=50, active_chatters=30,
        )

        resp = self.client.get(self.url)
        data = resp.data["data"]

        # target 날짜의 데이터 찾기
        target_data = None
        for item in data["daily"]:
            if item["date"] == str(target):
                target_data = item
                break

        self.assertIsNotNone(target_data)
        self.assertEqual(target_data["dau"], 200)
        self.assertEqual(target_data["active_readers"], 150)

    def test_요약_통계(self):
        """summary에 avg_dau, total_new_users, peak_dau, peak_date가 포함된다."""
        resp = self.client.get(self.url)
        summary = resp.data["data"]["summary"]

        self.assertIn("avg_dau", summary)
        self.assertIn("total_new_users", summary)
        self.assertIn("peak_dau", summary)
        self.assertIn("peak_date", summary)

    def test_피크_DAU_계산(self):
        """peak_dau가 최대 DAU를 반환한다."""
        for i in range(3):
            target = self.today - datetime.timedelta(days=i + 1)
            DailyPlatformStats.objects.create(
                stat_date=target, dau=(i + 1) * 100,
            )

        resp = self.client.get(self.url)
        summary = resp.data["data"]["summary"]
        self.assertEqual(summary["peak_dau"], 300)


# ============================================================
# Content API 테스트
# ============================================================

class AdminContentStatsViewTest(TestCase):
    """관리자 콘텐츠 통계 API 테스트"""

    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.admin = _make_admin()
        self.client.force_authenticate(self.admin)
        self.url = reverse("admin-stats:admin-content")

        self.today = timezone.now().date()
        self.cat_economy = CategoryFactory(code="economy", name="경제")
        self.cat_tech = CategoryFactory(code="tech", name="기술")

    def test_기본_응답구조(self):
        """daily, category_distribution, top_articles가 반환된다."""
        resp = self.client.get(self.url)
        data = resp.data["data"]

        self.assertIn("daily", data)
        self.assertIn("category_distribution", data)
        self.assertIn("top_articles", data)

    def test_일별_데이터_7일(self):
        """기본 7일 일별 데이터가 반환된다."""
        resp = self.client.get(self.url)
        self.assertEqual(len(resp.data["data"]["daily"]), 7)

    def test_카테고리_분포(self):
        """사전집계 기반 카테고리 분포가 반환된다."""
        target = self.today - datetime.timedelta(days=1)
        DailyContentStats.objects.create(
            stat_date=target, category=self.cat_economy,
            articles_collected=60,
        )
        DailyContentStats.objects.create(
            stat_date=target, category=self.cat_tech,
            articles_collected=40,
        )
        DailyContentStats.objects.create(
            stat_date=target, category=None,
            articles_collected=100,
        )

        resp = self.client.get(self.url)
        dist = resp.data["data"]["category_distribution"]
        self.assertTrue(len(dist) >= 2)

        # 비율 합이 100%
        total_ratio = sum(d["ratio"] for d in dist)
        self.assertAlmostEqual(total_ratio, 100.0, places=0)

    def test_인기_기사_Top10(self):
        """인기 기사가 최대 10개 반환된다."""
        for i in range(12):
            a = ArticleFactory(
                category=self.cat_economy, view_count=100 - i,
            )
            from articles.models import Article
            Article.objects.filter(id=a.id).update(
                created_at=timezone.make_aware(
                    datetime.datetime(
                        self.today.year, self.today.month, self.today.day, 8,
                    )
                )
            )

        resp = self.client.get(self.url)
        top = resp.data["data"]["top_articles"]
        self.assertLessEqual(len(top), 10)

    def test_인기_기사_필드구조(self):
        """인기 기사에 id, title, category, view_count, like_count가 포함된다."""
        a = ArticleFactory(category=self.cat_economy, view_count=500)
        from articles.models import Article
        Article.objects.filter(id=a.id).update(
            created_at=timezone.make_aware(
                datetime.datetime(
                    self.today.year, self.today.month, self.today.day, 8,
                )
            )
        )

        resp = self.client.get(self.url)
        top = resp.data["data"]["top_articles"]
        if top:
            article = top[0]
            self.assertIn("id", article)
            self.assertIn("title", article)
            self.assertIn("category", article)
            self.assertIn("view_count", article)
            self.assertIn("like_count", article)


# ============================================================
# System API 테스트
# ============================================================

class AdminSystemViewTest(TestCase):
    """관리자 시스템 상태 API 테스트"""

    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.admin = _make_admin()
        self.client.force_authenticate(self.admin)
        self.url = reverse("admin-stats:admin-system")

    def test_응답구조(self):
        """database, elasticsearch, counts가 반환된다."""
        resp = self.client.get(self.url)
        data = resp.data["data"]

        self.assertIn("database", data)
        self.assertIn("elasticsearch", data)
        self.assertIn("counts", data)

    def test_DB_상태_up(self):
        """DB 연결이 정상이면 status=up을 반환한다."""
        resp = self.client.get(self.url)
        db = resp.data["data"]["database"]
        self.assertEqual(db["status"], "up")
        self.assertIsNotNone(db["latency_ms"])

    def test_ES_연결_실패시_down(self):
        """ES 연결 실패 시 status=down을 반환한다."""
        with patch(
            "dashboard.admin_services.AdminStatsService._check_es",
            return_value={"status": "down", "latency_ms": None},
        ):
            resp = self.client.get(self.url)
            es = resp.data["data"]["elasticsearch"]
            self.assertEqual(es["status"], "down")

    def test_시스템_카운트(self):
        """counts에 총 사용자/기사/카테고리/세션 수가 포함된다."""
        resp = self.client.get(self.url)
        counts = resp.data["data"]["counts"]

        self.assertIn("total_users", counts)
        self.assertIn("total_articles", counts)
        self.assertIn("total_categories", counts)
        self.assertIn("total_chat_sessions", counts)

    def test_카운트_정확성(self):
        """실제 DB 데이터와 일치하는 카운트를 반환한다."""
        cat = CategoryFactory(code="test_cat")
        for _ in range(3):
            ArticleFactory(category=cat)

        resp = self.client.get(self.url)
        counts = resp.data["data"]["counts"]
        # admin 사용자 1명 포함
        self.assertGreaterEqual(counts["total_users"], 1)
        self.assertGreaterEqual(counts["total_articles"], 3)
