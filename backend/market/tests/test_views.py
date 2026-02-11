"""market API 엔드포인트 테스트"""

from decimal import Decimal

from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from articles.factories import ArticleFactory
from market.factories import (
    ArticleStockFactory,
    MarketIndexFactory,
    StockFactory,
    StockPriceFactory,
)


# ============================================================
# 시장 지수 API 테스트
# ============================================================


class MarketIndicesViewTest(TestCase):
    """GET /api/v1/market/indices 시장 지수 조회 테스트"""

    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.url = reverse("market:market-indices")

    def test_시장_지수_조회_성공(self):
        """시장 지수 목록을 조회한다"""
        MarketIndexFactory(name="KOSPI_V", value=Decimal("2500.00"), display_order=1)
        MarketIndexFactory(name="KOSDAQ_V", value=Decimal("800.00"), display_order=2)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        self.assertEqual(len(response.data["data"]), 2)

    def test_비활성_지수_제외(self):
        """is_active=False인 지수는 제외된다"""
        MarketIndexFactory(name="ACT_IDX", is_active=True)
        MarketIndexFactory(name="INACT_IDX", is_active=False)
        response = self.client.get(self.url)
        names = [item["name"] for item in response.data["data"]]
        self.assertIn("ACT_IDX", names)
        self.assertNotIn("INACT_IDX", names)

    def test_빈_지수_목록(self):
        """지수 데이터가 없으면 빈 리스트를 반환한다"""
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["data"], [])


# ============================================================
# 트렌딩 종목 API 테스트
# ============================================================


class TrendingStocksViewTest(TestCase):
    """GET /api/v1/market/trending 트렌딩 종목 조회 테스트"""

    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.url = reverse("market:market-trending")

    def test_트렌딩_종목_조회(self):
        """트렌딩 종목 목록을 조회한다"""
        StockFactory(symbol="TREND_1", name="트렌딩1")
        StockFactory(symbol="TREND_2", name="트렌딩2")
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        self.assertGreaterEqual(len(response.data["data"]), 2)

    def test_limit_파라미터(self):
        """limit 파라미터로 조회 개수를 제한한다"""
        for i in range(5):
            StockFactory(symbol=f"LIM_{i}")
        response = self.client.get(self.url, {"limit": 2})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertLessEqual(len(response.data["data"]), 2)

    def test_limit_음수_입력_최소값_보정(self):
        """limit가 음수면 최소 1로 보정되어야 한다"""
        for i in range(5):
            StockFactory(symbol=f"NEG_{i}")
        response = self.client.get(self.url, {"limit": -5})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["data"]), 1)

    def test_빈_종목_목록(self):
        """종목 데이터가 없으면 빈 리스트를 반환한다"""
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["data"], [])


# ============================================================
# 종목 상세 API 테스트
# ============================================================


class StockDetailViewTest(TestCase):
    """GET /api/v1/market/stocks/<symbol> 종목 상세 조회 테스트"""

    def setUp(self):
        self.client = APIClient()
        self.stock = StockFactory(symbol="DETAIL_005930", name="삼성전자")
        self.url = reverse("market:market-stock-detail", args=[self.stock.symbol])

    def test_종목_상세_조회_성공(self):
        """종목 상세 정보를 조회한다"""
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        self.assertEqual(response.data["data"]["symbol"], "DETAIL_005930")
        self.assertEqual(response.data["data"]["name"], "삼성전자")

    def test_존재하지_않는_종목_404(self):
        """존재하지 않는 종목 코드로 조회하면 404를 반환한다"""
        url = reverse("market:market-stock-detail", args=["NOEXIST999"])
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_시세_정보_포함(self):
        """최신 시세 정보가 포함된다"""
        StockPriceFactory(
            stock=self.stock,
            price=Decimal("75000.00"),
            change_percent=Decimal("2.5"),
        )
        response = self.client.get(self.url)
        data = response.data["data"]
        self.assertEqual(data["current_price"], 75000.0)

    def test_관련_기사_포함(self):
        """관련 기사 정보가 포함된다"""
        article = ArticleFactory(
            title="삼성전자 실적", url="https://market.test/article1"
        )
        ArticleStockFactory(article=article, stock=self.stock)
        response = self.client.get(self.url)
        related = response.data["data"]["related_articles"]
        self.assertEqual(len(related), 1)
        self.assertIn("삼성전자 실적", related[0]["title"])
