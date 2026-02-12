"""market 앱 모델 팩토리"""

from decimal import Decimal

import factory
from django.utils import timezone

from articles.factories import ArticleFactory
from market.models import ArticleStock, MarketIndex, Stock, StockPrice


class MarketIndexFactory(factory.django.DjangoModelFactory):
    """시장 지수 팩토리"""

    class Meta:
        model = MarketIndex
        django_get_or_create = ("name",)

    name = factory.Sequence(lambda n: f"INDEX_{n}")
    value = factory.Faker("pydecimal", left_digits=4, right_digits=2, min_value=1000, max_value=5000)
    change = factory.Faker("pydecimal", left_digits=2, right_digits=2, min_value=-50, max_value=50)
    change_percent = factory.Faker("pydecimal", left_digits=1, right_digits=4, min_value=-3, max_value=3)
    display_order = factory.Sequence(lambda n: n)
    is_active = True


class StockFactory(factory.django.DjangoModelFactory):
    """종목 팩토리"""

    class Meta:
        model = Stock
        django_get_or_create = ("symbol",)

    symbol = factory.Sequence(lambda n: f"{n:06d}")
    name = factory.Sequence(lambda n: f"종목{n}")
    market = "KOSPI"
    is_active = True


class StockPriceFactory(factory.django.DjangoModelFactory):
    """종목 시세 팩토리"""

    class Meta:
        model = StockPrice

    stock = factory.SubFactory(StockFactory)
    price = factory.Faker("pydecimal", left_digits=5, right_digits=2, min_value=1000, max_value=99999)
    change_percent = factory.Faker("pydecimal", left_digits=1, right_digits=4, min_value=-10, max_value=10)
    volume = factory.Faker("random_int", min=10000, max=10000000)
    recorded_at = factory.LazyFunction(timezone.now)


class ArticleStockFactory(factory.django.DjangoModelFactory):
    """기사-종목 연결 팩토리"""

    class Meta:
        model = ArticleStock
        django_get_or_create = ("article", "stock")

    article = factory.SubFactory(ArticleFactory)
    stock = factory.SubFactory(StockFactory)
    relevance_score = Decimal("0.8500")
    sentiment = "neutral"
    sentiment_score = Decimal("0.5000")
