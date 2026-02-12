"""관리자 통계 캐시 전략 테스트

캐시 적중, 무효화, aggregate_stats 후 캐시 클리어를 검증한다.
"""

import datetime
from io import StringIO
from unittest.mock import patch

from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.factories import UserFactory
from common.cache import cache_get, cache_set, invalidate_admin_stats_caches
from dashboard.models import DailyPlatformStats


class AdminStatsCacheTest(TestCase):
    """관리자 통계 캐시 테스트"""

    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.admin = UserFactory(role="admin")
        self.client.force_authenticate(self.admin)

    def test_overview_캐시_적중(self):
        """두 번째 overview 요청은 캐시에서 응답한다."""
        url = reverse("admin-stats:admin-overview")
        resp1 = self.client.get(url)
        self.assertEqual(resp1.status_code, 200)

        with patch("dashboard.admin_services.AdminStatsService.get_overview") as mock:
            resp2 = self.client.get(url)
            mock.assert_not_called()
            self.assertEqual(resp2.status_code, 200)

    def test_invalidate_admin_stats_caches_클리어(self):
        """invalidate_admin_stats_caches 호출 후 캐시가 무효화된다."""
        cache_set("ani:admin:overview", {"test": True}, 300)
        self.assertIsNotNone(cache_get("ani:admin:overview"))

        invalidate_admin_stats_caches()

        self.assertIsNone(cache_get("ani:admin:overview"))

    def test_aggregate_stats_후_캐시_무효화(self):
        """aggregate_stats 커맨드 실행 후 캐시가 무효화된다."""
        cache_set("ani:admin:overview", {"test": True}, 300)

        yesterday = (timezone.now() - datetime.timedelta(days=1)).date()
        out = StringIO()
        call_command(
            "aggregate_stats",
            date=yesterday.strftime("%Y-%m-%d"),
            stdout=out,
        )

        self.assertIn("캐시 무효화 완료", out.getvalue())
        self.assertIsNone(cache_get("ani:admin:overview"))

    def test_system_캐시_적중(self):
        """두 번째 system 요청은 캐시에서 응답한다."""
        url = reverse("admin-stats:admin-system")
        resp1 = self.client.get(url)
        self.assertEqual(resp1.status_code, 200)

        with patch("dashboard.admin_services.AdminStatsService.get_system_status") as mock:
            resp2 = self.client.get(url)
            mock.assert_not_called()
            self.assertEqual(resp2.status_code, 200)

    def test_users_period별_별도_캐시(self):
        """다른 period는 별도 캐시 키를 사용한다."""
        url = reverse("admin-stats:admin-users")
        resp1 = self.client.get(url, {"period": "7d"})
        resp2 = self.client.get(url, {"period": "30d"})

        # 둘 다 200이지만 데이터 길이가 다름
        self.assertEqual(resp1.status_code, 200)
        self.assertEqual(resp2.status_code, 200)
        self.assertNotEqual(
            len(resp1.data["data"]["daily"]),
            len(resp2.data["data"]["daily"]),
        )
