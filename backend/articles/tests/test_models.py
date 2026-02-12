"""articles 모델 단위 테스트"""

from datetime import timedelta

from django.db import IntegrityError
from django.test import TestCase
from django.utils import timezone

from accounts.factories import UserFactory
from articles.factories import (
    ArticleFactory,
    ArticleKeywordFactory,
    CategoryFactory,
    DeletedArticleFactory,
    KeywordFactory,
    LikeInteractionFactory,
    ReadInteractionFactory,
    SourceFactory,
    UserArticleInteractionFactory,
)
from articles.models import (
    Article,
    ArticleKeyword,
    Category,
    Keyword,
    Source,
    UserArticleInteraction,
)


# ============================================================
# Category 모델 테스트
# ============================================================


class CategoryModelTest(TestCase):
    """Category 모델 기본 동작 검증"""

    def test_카테고리_생성(self):
        """카테고리를 정상적으로 생성한다"""
        cat = CategoryFactory(code="economy", name="경제")
        self.assertEqual(cat.code, "economy")
        self.assertEqual(cat.name, "경제")
        self.assertTrue(cat.is_active)

    def test_str_반환값(self):
        """__str__은 카테고리명을 반환한다"""
        cat = CategoryFactory(name="정치")
        self.assertEqual(str(cat), "정치")

    def test_코드_유니크_제약조건(self):
        """동일 코드로 중복 생성 시 IntegrityError가 발생한다"""
        CategoryFactory(code="dup_code")
        with self.assertRaises(IntegrityError):
            Category.objects.create(code="dup_code", name="중복")

    def test_기본_정렬_display_order(self):
        """카테고리는 display_order 순으로 정렬된다"""
        cat_b = CategoryFactory(code="b_cat", display_order=2)
        cat_a = CategoryFactory(code="a_cat", display_order=1)
        cats = list(Category.objects.filter(code__in=["a_cat", "b_cat"]))
        self.assertEqual(cats[0], cat_a)
        self.assertEqual(cats[1], cat_b)


# ============================================================
# Source 모델 테스트
# ============================================================


class SourceModelTest(TestCase):
    """Source 모델 기본 동작 검증"""

    def test_출처_생성(self):
        """출처를 정상적으로 생성한다"""
        src = SourceFactory(name="연합뉴스", domain="yonhapnews.co.kr")
        self.assertEqual(src.name, "연합뉴스")
        self.assertEqual(src.domain, "yonhapnews.co.kr")

    def test_str_반환값(self):
        """__str__은 출처명을 반환한다"""
        src = SourceFactory(name="한겨레")
        self.assertEqual(str(src), "한겨레")

    def test_이름_유니크_제약조건(self):
        """동일 이름으로 중복 생성 시 IntegrityError가 발생한다"""
        SourceFactory(name="중복출처")
        with self.assertRaises(IntegrityError):
            Source.objects.create(name="중복출처", domain="different.com")

    def test_도메인_유니크_제약조건(self):
        """동일 도메인으로 중복 생성 시 IntegrityError가 발생한다"""
        SourceFactory(domain="dup.com")
        with self.assertRaises(IntegrityError):
            Source.objects.create(name="다른이름", domain="dup.com")


# ============================================================
# Article 모델 테스트
# ============================================================


class ArticleModelTest(TestCase):
    """Article 모델 기본 동작 검증"""

    def test_기사_생성(self):
        """기사를 정상적으로 생성한다"""
        article = ArticleFactory(title="테스트 기사", view_count=0)
        self.assertEqual(article.title, "테스트 기사")
        self.assertEqual(article.view_count, 0)
        self.assertEqual(article.like_count, 0)
        self.assertIsNone(article.deleted_at)

    def test_str_반환값(self):
        """__str__은 제목을 반환한다"""
        article = ArticleFactory(title="AI 시대 도래")
        self.assertEqual(str(article), "AI 시대 도래")

    def test_url_유니크_제약조건(self):
        """동일 URL로 중복 생성 시 IntegrityError가 발생한다"""
        ArticleFactory(url="https://test.com/dup")
        with self.assertRaises(IntegrityError):
            Article.objects.create(
                title="중복",
                write_date=timezone.now(),
                content="본문",
                url="https://test.com/dup",
            )

    def test_소프트_삭제(self):
        """deleted_at을 설정하면 소프트 삭제 상태가 된다"""
        article = ArticleFactory()
        article.deleted_at = timezone.now()
        article.save(update_fields=["deleted_at"])
        article.refresh_from_db()
        self.assertIsNotNone(article.deleted_at)

    def test_source_SET_NULL(self):
        """출처 삭제 시 기사의 source가 NULL이 된다"""
        src = SourceFactory()
        article = ArticleFactory(source=src)
        src.delete()
        article.refresh_from_db()
        self.assertIsNone(article.source)

    def test_category_SET_NULL(self):
        """카테고리 삭제 시 기사의 category가 NULL이 된다"""
        cat = CategoryFactory()
        article = ArticleFactory(category=cat)
        cat.delete()
        article.refresh_from_db()
        self.assertIsNone(article.category)


class ArticleBaseQuerysetTest(TestCase):
    """Article._base_queryset 검증"""

    def test_소프트_삭제_기사_제외(self):
        """_base_queryset은 삭제된 기사를 제외한다"""
        ArticleFactory(title="정상 기사")
        DeletedArticleFactory(title="삭제된 기사")
        qs = Article._base_queryset()
        titles = [a.title for a in qs]
        self.assertIn("정상 기사", titles)
        self.assertNotIn("삭제된 기사", titles)


class ArticleGetArticleListTest(TestCase):
    """Article.get_article_list 검증"""

    @classmethod
    def setUpTestData(cls):
        """테스트 데이터 준비"""
        cls.cat = CategoryFactory(code="tech", name="IT")
        cls.cat2 = CategoryFactory(code="economy", name="경제")
        base_time = timezone.now() - timedelta(hours=15)
        for i in range(15):
            article = ArticleFactory(
                category=cls.cat if i < 10 else cls.cat2,
                title=f"기사목록테스트 {i}",
                url=f"https://list-test.com/{i}",
                view_count=i * 10,
            )
            # write_date 수동 설정으로 순서 보장
            Article.objects.filter(pk=article.pk).update(
                write_date=base_time + timedelta(hours=i)
            )

    def test_전체_목록_조회(self):
        """기본 카테고리로 조회하면 모든 기사를 반환한다"""
        # 기본 파라미터(category 생략)로 전체 조회
        articles, total = Article.get_article_list(page=1, limit=20)
        self.assertEqual(total, 15)

    def test_카테고리_필터(self):
        """특정 카테고리로 필터링한다"""
        articles, total = Article.get_article_list(category="tech", page=1, limit=20)
        self.assertEqual(total, 10)

    def test_페이지네이션(self):
        """page와 limit에 따라 페이지네이션된다"""
        articles, total = Article.get_article_list(page=1, limit=5)
        self.assertEqual(len(articles), 5)
        self.assertEqual(total, 15)

    def test_인기순_정렬(self):
        """sort_by='popular'이면 view_count 내림차순으로 정렬한다"""
        articles, _ = Article.get_article_list(
            page=1, limit=3, sort_by="popular"
        )
        view_counts = [a.view_count for a in articles]
        self.assertEqual(view_counts, sorted(view_counts, reverse=True))


# ============================================================
# Keyword 모델 테스트
# ============================================================


class KeywordModelTest(TestCase):
    """Keyword 모델 기본 동작 검증"""

    def test_키워드_생성(self):
        """키워드를 정상적으로 생성한다"""
        kw = KeywordFactory(name="AI", count=0)
        self.assertEqual(kw.name, "AI")
        self.assertEqual(kw.count, 0)

    def test_str_반환값(self):
        """__str__은 키워드명을 반환한다"""
        kw = KeywordFactory(name="반도체")
        self.assertEqual(str(kw), "반도체")

    def test_이름_유니크_제약조건(self):
        """동일 이름으로 중복 생성 시 IntegrityError가 발생한다"""
        KeywordFactory(name="중복키워드")
        with self.assertRaises(IntegrityError):
            Keyword.objects.create(name="중복키워드")

    def test_기본_정렬_count_내림차순(self):
        """키워드는 count 내림차순으로 정렬된다"""
        kw_low = KeywordFactory(name="낮은", count=5)
        kw_high = KeywordFactory(name="높은", count=50)
        keywords = list(Keyword.objects.filter(name__in=["낮은", "높은"]))
        self.assertEqual(keywords[0], kw_high)
        self.assertEqual(keywords[1], kw_low)


# ============================================================
# ArticleKeyword 모델 테스트
# ============================================================


class ArticleKeywordModelTest(TestCase):
    """ArticleKeyword 모델 기본 동작 검증"""

    def test_기사_키워드_연결(self):
        """기사와 키워드를 연결한다"""
        ak = ArticleKeywordFactory()
        self.assertIsNotNone(ak.article)
        self.assertIsNotNone(ak.keyword)

    def test_str_반환값(self):
        """__str__은 'article_id-keyword_id' 형식을 반환한다"""
        ak = ArticleKeywordFactory()
        self.assertEqual(str(ak), f"{ak.article_id}-{ak.keyword_id}")

    def test_unique_together_제약조건(self):
        """동일 기사-키워드 조합은 중복 생성할 수 없다"""
        ak = ArticleKeywordFactory()
        with self.assertRaises(IntegrityError):
            ArticleKeyword.objects.create(
                article=ak.article, keyword=ak.keyword
            )

    def test_기사_삭제시_연쇄_삭제(self):
        """기사 삭제 시 연결 관계도 함께 삭제된다"""
        ak = ArticleKeywordFactory()
        article_id = ak.article.id
        ak.article.delete()
        self.assertFalse(ArticleKeyword.objects.filter(article_id=article_id).exists())


# ============================================================
# UserArticleInteraction 모델 테스트
# ============================================================


class UserArticleInteractionTest(TestCase):
    """UserArticleInteraction 모델 기본 동작 검증"""

    def test_좋아요_생성(self):
        """create_like로 좋아요 상호작용을 생성한다"""
        user = UserFactory()
        article = ArticleFactory()
        interaction = UserArticleInteraction.create_like(user, article)
        self.assertEqual(interaction.interaction_type, "like")
        self.assertEqual(interaction.user, user)
        self.assertEqual(interaction.article, article)

    def test_읽음_생성(self):
        """create_read로 읽음 상호작용을 생성한다"""
        user = UserFactory()
        article = ArticleFactory()
        interaction = UserArticleInteraction.create_read(user, article)
        self.assertEqual(interaction.interaction_type, "read")

    def test_읽음_멱등성(self):
        """create_read를 두 번 호출해도 1건만 생성된다"""
        user = UserFactory()
        article = ArticleFactory()
        UserArticleInteraction.create_read(user, article)
        UserArticleInteraction.create_read(user, article)
        count = UserArticleInteraction.objects.filter(
            user=user, article=article, interaction_type="read"
        ).count()
        self.assertEqual(count, 1)

    def test_좋아요_삭제(self):
        """delete_like로 좋아요를 삭제한다"""
        user = UserFactory()
        article = ArticleFactory()
        UserArticleInteraction.create_like(user, article)
        UserArticleInteraction.delete_like(user, article)
        self.assertFalse(
            UserArticleInteraction.objects.filter(
                user=user, article=article, interaction_type="like"
            ).exists()
        )

    def test_is_liked_by_user_좋아요_있음(self):
        """좋아요가 있으면 True를 반환한다"""
        user = UserFactory()
        article = ArticleFactory()
        UserArticleInteraction.create_like(user, article)
        self.assertTrue(UserArticleInteraction.is_liked_by_user(user, article))

    def test_is_liked_by_user_좋아요_없음(self):
        """좋아요가 없으면 False를 반환한다"""
        user = UserFactory()
        article = ArticleFactory()
        self.assertFalse(UserArticleInteraction.is_liked_by_user(user, article))

    def test_unique_together_제약조건(self):
        """동일 사용자-기사-타입 조합은 중복 생성할 수 없다"""
        interaction = LikeInteractionFactory()
        with self.assertRaises(IntegrityError):
            UserArticleInteraction.objects.create(
                user=interaction.user,
                article=interaction.article,
                interaction_type="like",
            )

    def test_사용자_삭제시_연쇄_삭제(self):
        """사용자 삭제 시 상호작용도 함께 삭제된다"""
        interaction = LikeInteractionFactory()
        user_id = interaction.user.id
        interaction.user.delete()
        self.assertFalse(
            UserArticleInteraction.objects.filter(user_id=user_id).exists()
        )


# ============================================================
# Article 클래스 메서드 테스트
# ============================================================


class ArticlePostArticleTest(TestCase):
    """Article.post_article 검증"""

    def test_기사_생성_및_키워드_연결(self):
        """post_article로 기사를 생성하고 키워드를 연결한다"""
        CategoryFactory(code="tech", name="IT")
        article = Article.post_article(
            title="AI 뉴스",
            writer="기자",
            write_date=timezone.now(),
            category="tech",
            content="AI 관련 본문",
            url="https://test.com/ai-news",
            keywords=["AI", "머신러닝"],
        )
        self.assertEqual(article.title, "AI 뉴스")
        self.assertEqual(article.category.code, "tech")
        # 키워드 연결 확인
        keyword_names = set(
            article.article_keywords.values_list("keyword__name", flat=True)
        )
        self.assertEqual(keyword_names, {"AI", "머신러닝"})

    def test_키워드_없이_기사_생성(self):
        """키워드 없이도 기사를 생성할 수 있다"""
        article = Article.post_article(
            title="단순 기사",
            writer="기자",
            write_date=timezone.now(),
            category=None,
            content="본문",
            url="https://test.com/simple",
        )
        self.assertIsNotNone(article.pk)
        self.assertEqual(article.article_keywords.count(), 0)

    def test_키워드_카운트_증가(self):
        """기사 생성 시 연결된 키워드의 count가 증가한다"""
        Article.post_article(
            title="카운트 테스트",
            writer="기자",
            write_date=timezone.now(),
            category=None,
            content="본문",
            url="https://test.com/count",
            keywords=["테스트키워드"],
        )
        kw = Keyword.objects.get(name="테스트키워드")
        self.assertEqual(kw.count, 1)


class ArticleFavoriteTest(TestCase):
    """Article 즐겨찾기/통계 메서드 검증"""

    @classmethod
    def setUpTestData(cls):
        cls.user = UserFactory()
        cls.cat = CategoryFactory(code="fav_tech", name="기술")
        cls.cat2 = CategoryFactory(code="fav_econ", name="경제")
        # 기술 기사 3개에 좋아요
        for i in range(3):
            article = ArticleFactory(
                category=cls.cat, url=f"https://fav.test/{i}"
            )
            LikeInteractionFactory(user=cls.user, article=article)
        # 경제 기사 1개에 좋아요
        article = ArticleFactory(
            category=cls.cat2, url="https://fav.test/econ"
        )
        LikeInteractionFactory(user=cls.user, article=article)

    def test_get_my_favorite_category(self):
        """사용자의 선호 카테고리를 반환한다"""
        result = Article.get_my_favorite_category(self.user.id)
        self.assertIn("기술", result)
        self.assertEqual(result["기술"], 3)
        self.assertIn("경제", result)
        self.assertEqual(result["경제"], 1)

    def test_get_favorite_articles(self):
        """사용자가 좋아요한 기사 목록을 반환한다"""
        result = Article.get_favorite_articles(self.user.id)
        self.assertEqual(len(result), 4)
        # 각 항목에 필수 키가 존재
        for item in result:
            self.assertIn("id", item)
            self.assertIn("title", item)
