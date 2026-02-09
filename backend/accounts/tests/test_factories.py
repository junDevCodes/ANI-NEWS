"""팩토리 검증 테스트"""

from django.test import TestCase

from accounts.factories import AdminUserFactory, UserFactory
from articles.factories import (
    ArticleFactory,
    ArticleKeywordFactory,
    CategoryFactory,
    KeywordFactory,
    LikeInteractionFactory,
    ReadInteractionFactory,
    SourceFactory,
)
from chat.factories import AssistantMessageFactory, ChatSessionFactory
from market.factories import (
    ArticleStockFactory,
    MarketIndexFactory,
    StockFactory,
    StockPriceFactory,
)


class FactoryIntegrationTest(TestCase):
    """모든 팩토리가 유효한 인스턴스를 생성하는지 검증"""

    def test_모든_팩토리_인스턴스_생성(self):
        """전체 팩토리 체인을 검증한다"""
        user = UserFactory()
        admin = AdminUserFactory()
        cat = CategoryFactory(code="economy", name="경제")
        src = SourceFactory()
        article = ArticleFactory(category=cat, source=src)
        kw = KeywordFactory(name="테스트키워드")
        ArticleKeywordFactory(article=article, keyword=kw)
        LikeInteractionFactory(user=user, article=article)
        ReadInteractionFactory(user=user, article=article)
        session = ChatSessionFactory(user=user)
        AssistantMessageFactory(session=session)
        MarketIndexFactory(name="KOSPI")
        stock = StockFactory(symbol="005930", name="삼성전자")
        StockPriceFactory(stock=stock)
        ArticleStockFactory(article=article, stock=stock)

        self.assertIsNotNone(user.pk)
        self.assertTrue(admin.is_staff)
        self.assertEqual(article.category.code, "economy")
        self.assertEqual(stock.name, "삼성전자")

    def test_배치_생성(self):
        """create_batch로 대량 인스턴스 생성을 검증한다"""
        users = UserFactory.create_batch(5)
        articles = ArticleFactory.create_batch(10)

        self.assertEqual(len(users), 5)
        self.assertEqual(len(articles), 10)
        # 각 기사가 고유 URL을 가지는지 확인
        urls = [a.url for a in articles]
        self.assertEqual(len(set(urls)), 10)
