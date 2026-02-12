"""articles 시리얼라이저 단위 테스트"""

from unittest.mock import MagicMock

from django.test import TestCase
from django.utils import timezone

from accounts.factories import UserFactory
from articles.factories import (
    ArticleFactory,
    ArticleKeywordFactory,
    CategoryFactory,
    KeywordFactory,
    LikeInteractionFactory,
    SourceFactory,
)
from articles.serializers import (
    ArticleCreateSerializer,
    ArticleDetailSerializer,
    ArticleLikeResponseSerializer,
    ArticleListSerializer,
    ArticleSearchResultSerializer,
    CategorySerializer,
    KeywordSerializer,
    SourceSerializer,
)


# ============================================================
# 관계 데이터 시리얼라이저 테스트
# ============================================================


class CategorySerializerTest(TestCase):
    """CategorySerializer 검증"""

    def test_필드_직렬화(self):
        """id, code, name 필드가 정상 직렬화된다"""
        cat = CategoryFactory(code="tech", name="기술")
        data = CategorySerializer(cat).data
        self.assertEqual(data["id"], cat.id)
        self.assertEqual(data["code"], "tech")
        self.assertEqual(data["name"], "기술")


class SourceSerializerTest(TestCase):
    """SourceSerializer 검증"""

    def test_필드_직렬화(self):
        """id, name, domain, logo_url 필드가 정상 직렬화된다"""
        src = SourceFactory(name="연합뉴스", domain="yna.co.kr")
        data = SourceSerializer(src).data
        self.assertEqual(data["name"], "연합뉴스")
        self.assertEqual(data["domain"], "yna.co.kr")


class KeywordSerializerTest(TestCase):
    """KeywordSerializer 검증"""

    def test_필드_직렬화(self):
        """id, name 필드가 정상 직렬화된다"""
        kw = KeywordFactory(name="AI")
        data = KeywordSerializer(kw).data
        self.assertEqual(data["name"], "AI")


# ============================================================
# 기사 목록 시리얼라이저 테스트
# ============================================================


class ArticleListSerializerTest(TestCase):
    """ArticleListSerializer 검증"""

    def setUp(self):
        self.cat = CategoryFactory(code="tech", name="기술")
        self.src = SourceFactory(name="시리얼라이저테스트출처", domain="ser.test.com")
        self.article = ArticleFactory(
            category=self.cat,
            source=self.src,
            title="시리얼라이저 테스트 기사",
            url="https://ser.test.com/1",
        )
        self.kw = KeywordFactory(name="시리얼키워드")
        ArticleKeywordFactory(article=self.article, keyword=self.kw)

    def test_JSON_API_구조(self):
        """id, type, attributes, relationships, _links 구조를 반환한다"""
        data = ArticleListSerializer(self.article).data
        self.assertIn("id", data)
        self.assertEqual(data["type"], "article")
        self.assertIn("attributes", data)
        self.assertIn("relationships", data)
        self.assertIn("_links", data)

    def test_attributes_필드(self):
        """attributes에 필수 필드들이 포함된다"""
        data = ArticleListSerializer(self.article).data
        attrs = data["attributes"]
        self.assertEqual(attrs["title"], "시리얼라이저 테스트 기사")
        self.assertIn("writer", attrs)
        self.assertIn("view_count", attrs)
        self.assertIn("like_count", attrs)
        self.assertIn("is_liked", attrs)

    def test_미인증_사용자_is_liked_False(self):
        """미인증 사용자의 is_liked는 항상 False이다"""
        data = ArticleListSerializer(self.article).data
        self.assertFalse(data["attributes"]["is_liked"])

    def test_인증_사용자_좋아요_시_is_liked_True(self):
        """인증 사용자가 좋아요한 기사의 is_liked는 True이다"""
        user = UserFactory()
        LikeInteractionFactory(user=user, article=self.article)
        mock_request = MagicMock()
        mock_request.user = user  # 실제 User 객체 (is_authenticated=True 기본)
        mock_request.build_absolute_uri.return_value = "http://testserver/api/v1"
        data = ArticleListSerializer(
            self.article, context={"request": mock_request}
        ).data
        self.assertTrue(data["attributes"]["is_liked"])

    def test_relationships_카테고리(self):
        """relationships에 카테고리 정보가 포함된다"""
        data = ArticleListSerializer(self.article).data
        rels = data["relationships"]
        self.assertIn("category", rels)
        self.assertEqual(rels["category"]["code"], "tech")

    def test_relationships_출처(self):
        """relationships에 출처 정보가 포함된다"""
        data = ArticleListSerializer(self.article).data
        rels = data["relationships"]
        self.assertIn("source", rels)
        self.assertEqual(rels["source"]["name"], "시리얼라이저테스트출처")

    def test_relationships_키워드(self):
        """relationships에 키워드 목록이 포함된다"""
        data = ArticleListSerializer(self.article).data
        rels = data["relationships"]
        keyword_names = [kw["name"] for kw in rels["keywords"]]
        self.assertIn("시리얼키워드", keyword_names)

    def test_links_구조(self):
        """_links에 self, like, stocks URL이 포함된다"""
        data = ArticleListSerializer(self.article).data
        links = data["_links"]
        self.assertIn(str(self.article.id), links["self"])
        self.assertIn("like", links["like"])
        self.assertIn("stocks", links["stocks"])


# ============================================================
# 기사 상세 시리얼라이저 테스트
# ============================================================


class ArticleDetailSerializerTest(TestCase):
    """ArticleDetailSerializer 검증"""

    def test_본문_포함(self):
        """상세 시리얼라이저는 content를 포함한다"""
        article = ArticleFactory(content="상세 본문 내용")
        data = ArticleDetailSerializer(article).data
        self.assertEqual(data["attributes"]["content"], "상세 본문 내용")

    def test_원본_URL_포함(self):
        """상세 시리얼라이저는 original_url을 포함한다"""
        article = ArticleFactory(url="https://detail.test.com/1")
        data = ArticleDetailSerializer(article).data
        self.assertEqual(data["attributes"]["original_url"], "https://detail.test.com/1")

    def test_관련_기사_포함(self):
        """같은 카테고리의 관련 기사가 relationships에 포함된다"""
        cat = CategoryFactory(code="related_test", name="관련")
        article = ArticleFactory(category=cat, url="https://related.test/main")
        ArticleFactory(category=cat, url="https://related.test/1")
        ArticleFactory(category=cat, url="https://related.test/2")
        data = ArticleDetailSerializer(article).data
        rels = data["relationships"]
        self.assertIn("related_articles", rels)
        self.assertEqual(len(rels["related_articles"]), 2)


# ============================================================
# 기사 생성 시리얼라이저 테스트
# ============================================================


class ArticleCreateSerializerTest(TestCase):
    """ArticleCreateSerializer 검증"""

    def setUp(self):
        self.valid_data = {
            "title": "테스트 기사",
            "writer": "기자",
            "write_date": "2026-02-06T10:00:00+09:00",
            "category": "tech",
            "content": "기사 본문",
            "url": "https://create.test.com/1",
        }

    def test_유효한_데이터(self):
        """유효한 데이터로 검증이 통과한다"""
        serializer = ArticleCreateSerializer(data=self.valid_data)
        self.assertTrue(serializer.is_valid())

    def test_title_필수(self):
        """title이 없으면 검증 실패"""
        data = {**self.valid_data}
        del data["title"]
        serializer = ArticleCreateSerializer(data=data)
        self.assertFalse(serializer.is_valid())
        self.assertIn("title", serializer.errors)

    def test_url_형식_검증(self):
        """url이 올바른 URL 형식이어야 한다"""
        data = {**self.valid_data, "url": "not-a-url"}
        serializer = ArticleCreateSerializer(data=data)
        self.assertFalse(serializer.is_valid())
        self.assertIn("url", serializer.errors)

    def test_키워드_선택적(self):
        """keywords는 선택적이다"""
        serializer = ArticleCreateSerializer(data=self.valid_data)
        self.assertTrue(serializer.is_valid())

    def test_키워드_리스트_검증(self):
        """keywords가 포함되면 리스트여야 한다"""
        data = {**self.valid_data, "keywords": ["AI", "반도체"]}
        serializer = ArticleCreateSerializer(data=data)
        self.assertTrue(serializer.is_valid())
        self.assertEqual(serializer.validated_data["keywords"], ["AI", "반도체"])


# ============================================================
# 좋아요 응답 시리얼라이저 테스트
# ============================================================


class ArticleLikeResponseSerializerTest(TestCase):
    """ArticleLikeResponseSerializer 검증"""

    def test_직렬화(self):
        """article_id, is_liked, like_count를 정상 직렬화한다"""
        data = ArticleLikeResponseSerializer(
            {"article_id": 1, "is_liked": True, "like_count": 5}
        ).data
        self.assertEqual(data["article_id"], 1)
        self.assertTrue(data["is_liked"])
        self.assertEqual(data["like_count"], 5)
