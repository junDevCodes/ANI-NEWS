"""articles 앱 모델 팩토리"""

import factory
from django.utils import timezone

from accounts.factories import UserFactory
from articles.models import (
    Article,
    ArticleKeyword,
    Category,
    Keyword,
    Source,
    UserArticleInteraction,
)


class CategoryFactory(factory.django.DjangoModelFactory):
    """카테고리 팩토리"""

    class Meta:
        model = Category
        django_get_or_create = ("code",)

    code = factory.Sequence(lambda n: f"cat_{n}")
    name = factory.Sequence(lambda n: f"카테고리{n}")
    display_order = factory.Sequence(lambda n: n)
    is_active = True


class SourceFactory(factory.django.DjangoModelFactory):
    """뉴스 출처 팩토리"""

    class Meta:
        model = Source
        django_get_or_create = ("name",)

    name = factory.Sequence(lambda n: f"뉴스소스{n}")
    domain = factory.Sequence(lambda n: f"news{n}.example.com")
    is_active = True


class ArticleFactory(factory.django.DjangoModelFactory):
    """뉴스 기사 팩토리"""

    class Meta:
        model = Article

    source = factory.SubFactory(SourceFactory)
    category = factory.SubFactory(CategoryFactory)
    title = factory.Sequence(lambda n: f"테스트 기사 제목 {n}")
    summary = factory.Faker("sentence", locale="ko_KR")
    writer = factory.Faker("name", locale="ko_KR")
    write_date = factory.LazyFunction(timezone.now)
    content = factory.Faker("text", max_nb_chars=500, locale="ko_KR")
    url = factory.Sequence(lambda n: f"https://news.example.com/article/{n}")
    image_url = factory.Sequence(lambda n: f"https://img.example.com/{n}.jpg")
    view_count = factory.Faker("random_int", min=0, max=1000)
    like_count = 0


class DeletedArticleFactory(ArticleFactory):
    """소프트 삭제된 기사 팩토리"""

    deleted_at = factory.LazyFunction(timezone.now)


class KeywordFactory(factory.django.DjangoModelFactory):
    """키워드 팩토리"""

    class Meta:
        model = Keyword
        django_get_or_create = ("name",)

    name = factory.Sequence(lambda n: f"키워드{n}")
    count = factory.Faker("random_int", min=1, max=100)


class ArticleKeywordFactory(factory.django.DjangoModelFactory):
    """기사-키워드 연결 팩토리"""

    class Meta:
        model = ArticleKeyword
        django_get_or_create = ("article", "keyword")

    article = factory.SubFactory(ArticleFactory)
    keyword = factory.SubFactory(KeywordFactory)
    relevance_score = factory.Faker(
        "pydecimal", left_digits=1, right_digits=4, min_value=0, max_value=1
    )


class UserArticleInteractionFactory(factory.django.DjangoModelFactory):
    """사용자-기사 상호작용 팩토리"""

    class Meta:
        model = UserArticleInteraction
        django_get_or_create = ("user", "article", "interaction_type")

    user = factory.SubFactory(UserFactory)
    article = factory.SubFactory(ArticleFactory)
    interaction_type = "like"


class LikeInteractionFactory(UserArticleInteractionFactory):
    """좋아요 상호작용 팩토리"""

    interaction_type = "like"


class ReadInteractionFactory(UserArticleInteractionFactory):
    """읽음 상호작용 팩토리"""

    interaction_type = "read"
