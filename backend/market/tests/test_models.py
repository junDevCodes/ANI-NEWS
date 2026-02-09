"""market 모델 단위 테스트"""

from decimal import Decimal

from django.db import IntegrityError
from django.test import TestCase
from django.utils import timezone

from articles.factories import ArticleFactory
from market.factories import (
    ArticleStockFactory,
    MarketIndexFactory,
    StockFactory,
    StockPriceFactory,
)
from market.models import ArticleStock, MarketIndex, Stock, StockPrice


# ============================================================
# MarketIndex 모델 테스트
# ============================================================


class MarketIndexModelTest(TestCase):
    """MarketIndex 모델 기본 동작 검증"""

    def test_시장_지수_생성(self):
        """시장 지수를 정상적으로 생성한다"""
        idx = MarketIndexFactory(
            name="KOSPI", value=Decimal("2500.00"), change=Decimal("15.50")
        )
        self.assertEqual(idx.name, "KOSPI")
        self.assertEqual(idx.value, Decimal("2500.00"))
        self.assertTrue(idx.is_active)

    def test_str_반환값(self):
        """__str__은 '{name}: {value}' 형식을 반환한다"""
        idx = MarketIndexFactory(name="KOSDAQ", value=Decimal("800.00"))
        self.assertIn("KOSDAQ", str(idx))
        self.assertIn("800", str(idx))

    def test_이름_유니크_제약조건(self):
        """동일 이름으로 중복 생성 시 IntegrityError가 발생한다"""
        MarketIndex.objects.create(name="DUP_INDEX", value=100)
        with self.assertRaises(IntegrityError):
            MarketIndex.objects.create(name="DUP_INDEX", value=200)

    def test_기본_정렬_display_order(self):
        """시장 지수는 display_order 순으로 정렬된다"""
        idx_b = MarketIndexFactory(name="IDX_B", display_order=2)
        idx_a = MarketIndexFactory(name="IDX_A", display_order=1)
        indices = list(MarketIndex.objects.filter(name__startswith="IDX_"))
        self.assertEqual(indices[0].name, "IDX_A")


# ============================================================
# Stock 모델 테스트
# ============================================================


class StockModelTest(TestCase):
    """Stock 모델 기본 동작 검증"""

    def test_종목_생성(self):
        """종목을 정상적으로 생성한다"""
        stock = StockFactory(symbol="005930", name="삼성전자", market="KOSPI")
        self.assertEqual(stock.symbol, "005930")
        self.assertEqual(stock.name, "삼성전자")
        self.assertEqual(stock.market, "KOSPI")
        self.assertTrue(stock.is_active)

    def test_str_반환값(self):
        """__str__은 '{name} ({symbol})' 형식을 반환한다"""
        stock = StockFactory(symbol="AAPL", name="Apple")
        self.assertEqual(str(stock), "Apple (AAPL)")

    def test_심볼_유니크_제약조건(self):
        """동일 심볼로 중복 생성 시 IntegrityError가 발생한다"""
        StockFactory(symbol="DUP_SYM")
        with self.assertRaises(IntegrityError):
            Stock.objects.create(symbol="DUP_SYM", name="중복", market="KOSPI")


# ============================================================
# StockPrice 모델 테스트
# ============================================================


class StockPriceModelTest(TestCase):
    """StockPrice 모델 기본 동작 검증"""

    def test_시세_생성(self):
        """종목 시세를 정상적으로 생성한다"""
        price = StockPriceFactory(price=Decimal("75000.00"), change_percent=Decimal("2.5"))
        self.assertEqual(price.price, Decimal("75000.00"))
        self.assertIsNotNone(price.stock)

    def test_str_반환값(self):
        """__str__에 종목명과 가격이 포함된다"""
        stock = StockFactory(name="삼성전자", symbol="SSE_STR")
        price = StockPriceFactory(stock=stock, price=Decimal("75000.00"))
        self.assertIn("삼성전자", str(price))

    def test_종목_삭제시_연쇄_삭제(self):
        """종목 삭제 시 시세 기록도 함께 삭제된다"""
        price = StockPriceFactory()
        stock_id = price.stock.id
        price.stock.delete()
        self.assertFalse(StockPrice.objects.filter(stock_id=stock_id).exists())

    def test_기본_정렬_recorded_at_내림차순(self):
        """시세는 recorded_at 내림차순으로 정렬된다"""
        from datetime import timedelta

        stock = StockFactory(symbol="ORDER_TEST")
        p1 = StockPriceFactory(
            stock=stock,
            recorded_at=timezone.now() - timedelta(hours=1),
        )
        p2 = StockPriceFactory(
            stock=stock,
            recorded_at=timezone.now(),
        )
        prices = list(StockPrice.objects.filter(stock=stock))
        self.assertEqual(prices[0], p2)  # 최신이 먼저


# ============================================================
# ArticleStock 모델 테스트
# ============================================================


class ArticleStockModelTest(TestCase):
    """ArticleStock 모델 기본 동작 검증"""

    def test_기사_종목_연결(self):
        """기사와 종목을 연결한다"""
        astock = ArticleStockFactory(sentiment="positive")
        self.assertIsNotNone(astock.article)
        self.assertIsNotNone(astock.stock)
        self.assertEqual(astock.sentiment, "positive")

    def test_str_반환값(self):
        """__str__에 기사 제목과 종목명이 포함된다"""
        article = ArticleFactory(title="반도체 뉴스", url="https://astock.test/str")
        stock = StockFactory(name="삼성전자", symbol="STR_TEST")
        astock = ArticleStockFactory(article=article, stock=stock)
        self.assertIn("반도체", str(astock))
        self.assertIn("삼성전자", str(astock))

    def test_unique_together_제약조건(self):
        """동일 기사-종목 조합은 중복 생성할 수 없다"""
        astock = ArticleStockFactory()
        with self.assertRaises(IntegrityError):
            ArticleStock.objects.create(
                article=astock.article, stock=astock.stock
            )

    def test_기사_삭제시_연쇄_삭제(self):
        """기사 삭제 시 연결 관계도 함께 삭제된다"""
        astock = ArticleStockFactory()
        article_id = astock.article.id
        astock.article.delete()
        self.assertFalse(ArticleStock.objects.filter(article_id=article_id).exists())
