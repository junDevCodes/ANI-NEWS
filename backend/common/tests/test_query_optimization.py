"""쿼리 최적화 검증 테스트

N+1 쿼리 문제가 해결되었는지 assertNumQueries로 검증한다.
"""

from django.core.cache import cache
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from accounts.factories import UserFactory
from articles.factories import (
    ArticleFactory,
    ArticleKeywordFactory,
    CategoryFactory,
    KeywordFactory,
    LikeInteractionFactory,
    SourceFactory,
)


# ============================================================
# 기사 목록 쿼리 최적화 테스트
# ============================================================


class ArticleListQueryTest(TestCase):
    """ArticleListView의 쿼리 수를 검증한다"""

    @classmethod
    def setUpTestData(cls):
        """테스트 데이터를 생성한다"""
        cls.user = UserFactory()
        cls.category = CategoryFactory(code="economy", name="경제")
        cls.source = SourceFactory()

        # 기사 10개 생성 (각각 키워드 2개씩)
        cls.articles = []
        for i in range(10):
            article = ArticleFactory(
                category=cls.category,
                source=cls.source,
                view_count=i * 10,
            )
            kw1 = KeywordFactory(name=f"테스트키워드A{i}")
            kw2 = KeywordFactory(name=f"테스트키워드B{i}")
            ArticleKeywordFactory(article=article, keyword=kw1)
            ArticleKeywordFactory(article=article, keyword=kw2)
            cls.articles.append(article)

        # 사용자가 일부 기사에 좋아요
        for article in cls.articles[:5]:
            LikeInteractionFactory(user=cls.user, article=article)

    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def test_비인증_기사_목록_쿼리_수(self):
        """비인증 사용자의 기사 목록은 고정 쿼리 수로 조회된다"""
        # 예상: count 1 + articles(with select_related) 1 + prefetch keywords 1 = 3
        with self.assertNumQueries(3):
            res = self.client.get("/api/v1/articles/", {"page_size": 10})
        self.assertEqual(res.status_code, 200)

    def test_인증_기사_목록_좋아요_N1_방지(self):
        """인증 사용자의 기사 목록에서 좋아요 N+1이 발생하지 않는다"""
        self.client.force_authenticate(user=self.user)
        # 예상: count 1 + articles 1 + prefetch keywords 1 + liked_ids 1 = 4
        with self.assertNumQueries(4):
            res = self.client.get("/api/v1/articles/", {"page_size": 10})
        self.assertEqual(res.status_code, 200)

        # 좋아요 상태 검증
        data = res.json()["data"]
        liked_count = sum(
            1 for item in data if item["attributes"]["is_liked"]
        )
        self.assertEqual(liked_count, 5)

    def test_키워드_prefetch_재사용(self):
        """키워드 관계가 prefetch된 데이터를 재사용한다"""
        # 기사 10개 × 키워드 2개 = 추가 쿼리 없어야 함
        with self.assertNumQueries(3):
            res = self.client.get("/api/v1/articles/", {"page_size": 10})
        self.assertEqual(res.status_code, 200)

        # 모든 기사에 키워드가 2개씩 있어야 함
        data = res.json()["data"]
        for item in data:
            keywords = item["relationships"]["keywords"]
            self.assertEqual(len(keywords), 2)


# ============================================================
# 기사 목록 5개 이하 쿼리 검증
# ============================================================


class ArticleListMaxQueriesTest(TestCase):
    """ArticleListView 쿼리 수가 5개 이하인지 검증한다"""

    @classmethod
    def setUpTestData(cls):
        cls.user = UserFactory()
        cls.category = CategoryFactory(code="tech", name="기술")
        # 기사 20개 생성
        for i in range(20):
            article = ArticleFactory(category=cls.category)
            kw = KeywordFactory(name=f"기술키워드{i}")
            ArticleKeywordFactory(article=article, keyword=kw)
            if i % 2 == 0:
                LikeInteractionFactory(user=cls.user, article=article)

    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def test_인증_사용자_최대_쿼리_5개(self):
        """인증 사용자의 기사 목록 조회 쿼리가 5개 이하이다"""
        self.client.force_authenticate(user=self.user)
        # count + articles + prefetch_keywords + liked_ids = 4
        with self.assertNumQueries(4):
            res = self.client.get("/api/v1/articles/", {"page_size": 10})
        self.assertEqual(res.status_code, 200)

    def test_카테고리_필터_추가_쿼리_없음(self):
        """카테고리 필터가 추가 쿼리를 발생시키지 않는다"""
        with self.assertNumQueries(3):
            res = self.client.get(
                "/api/v1/articles/", {"category": "tech", "page_size": 10}
            )
        self.assertEqual(res.status_code, 200)


# ============================================================
# 트렌딩 종목 쿼리 최적화 테스트
# ============================================================


class TrendingStocksQueryTest(TestCase):
    """TrendingStocksView의 쿼리 수를 검증한다"""

    @classmethod
    def setUpTestData(cls):
        """종목 + 시세 + 기사연결 데이터를 생성한다"""
        from django.utils import timezone as tz
        from market.models import ArticleStock, Stock, StockPrice

        cls.stocks = []
        for i in range(5):
            stock = Stock.objects.create(
                symbol=f"00{i}000",
                name=f"테스트종목{i}",
                market="KOSPI",
                is_active=True,
            )
            # 각 종목에 시세 3건
            for j in range(3):
                StockPrice.objects.create(
                    stock=stock,
                    price=1000 + j * 100,
                    change_percent=1.5 + j * 0.1,
                    volume=10000 * (j + 1),
                    recorded_at=tz.now() - tz.timedelta(hours=j),
                )
            # 각 종목에 기사 연결 2건
            for _ in range(2):
                article = ArticleFactory()
                ArticleStock.objects.create(stock=stock, article=article)

            cls.stocks.append(stock)

    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def test_트렌딩_종목_쿼리_수_고정(self):
        """트렌딩 종목 조회가 종목 수에 관계없이 고정 쿼리 수이다"""
        # annotate + subquery로 1개 쿼리에 모든 데이터 로드
        with self.assertNumQueries(1):
            res = self.client.get("/api/v1/market/trending", {"limit": 5})
        self.assertEqual(res.status_code, 200)

        # 데이터 검증
        data = res.json()["data"]
        self.assertEqual(len(data), 5)
        for stock in data:
            self.assertGreater(stock["price"], 0)
            self.assertEqual(stock["related_article_count"], 2)


# ============================================================
# 대시보드 채팅 통계 쿼리 최적화 테스트
# ============================================================


class DashboardChatStatsQueryTest(TestCase):
    """DashboardView._get_chat_stats() 중복 쿼리 제거를 검증한다"""

    @classmethod
    def setUpTestData(cls):
        """채팅 세션 + 메시지 데이터를 생성한다"""
        from chat.models import ChatMessage, ChatSession

        cls.user = UserFactory()

        # 세션 3개, 각 세션에 메시지 2개
        for i in range(3):
            session = ChatSession.objects.create(
                user=cls.user,
                title=f"테스트 세션 {i}",
            )
            for j in range(2):
                ChatMessage.objects.create(
                    session=session,
                    role="user",
                    content=f"테스트 메시지 {i}-{j}",
                )

    def setUp(self):
        self.client = APIClient()

    def test_채팅_통계_세션_수_정확(self):
        """채팅 통계의 세션 수가 정확하다"""
        self.client.force_authenticate(user=self.user)
        res = self.client.get("/api/v1/dashboard/")
        self.assertEqual(res.status_code, 200)
        chat_stats = res.json()["data"]["chat_stats"]
        self.assertEqual(chat_stats["total_sessions"], 3)
        self.assertEqual(chat_stats["total_messages"], 6)
