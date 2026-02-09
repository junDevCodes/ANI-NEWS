"""articles API 엔드포인트 테스트"""

from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from accounts.factories import AdminUserFactory, UserFactory
from articles.factories import (
    ArticleFactory,
    CategoryFactory,
    DeletedArticleFactory,
    SourceFactory,
)
from articles.models import Article, UserArticleInteraction


# ============================================================
# 기사 목록 조회 API 테스트
# ============================================================


class ArticleListViewTest(TestCase):
    """GET /api/v1/articles/ 기사 목록 조회 테스트"""

    @classmethod
    def setUpTestData(cls):
        cls.cat = CategoryFactory(code="list_tech", name="기술")
        cls.cat2 = CategoryFactory(code="list_econ", name="경제")
        cls.src = SourceFactory(name="리스트테스트출처", domain="list.test.com")
        base_time = timezone.now() - timedelta(hours=15)
        for i in range(12):
            article = ArticleFactory(
                category=cls.cat if i < 8 else cls.cat2,
                source=cls.src,
                title=f"목록조회테스트 {i}",
                url=f"https://list.test.com/{i}",
                view_count=i * 10,
            )
            Article.objects.filter(pk=article.pk).update(
                write_date=base_time + timedelta(hours=i)
            )

    def setUp(self):
        self.client = APIClient()
        self.url = reverse("articles:article-list")

    def test_기본_목록_조회(self):
        """기본 파라미터로 기사 목록을 조회한다"""
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        self.assertIn("data", response.data)
        self.assertIn("pagination", response.data)

    def test_카테고리_필터(self):
        """category 파라미터로 필터링한다"""
        response = self.client.get(self.url, {"category": "list_tech"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["pagination"]["total_count"], 8)

    def test_페이지_크기_지정(self):
        """page_size 파라미터로 페이지 크기를 지정한다"""
        response = self.client.get(self.url, {"page_size": 5})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["data"]), 5)

    def test_인기순_정렬(self):
        """sort=popular로 view_count 기준 정렬한다"""
        response = self.client.get(self.url, {"sort": "popular", "page_size": 3})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data["data"]
        view_counts = [item["attributes"]["view_count"] for item in data]
        self.assertEqual(view_counts, sorted(view_counts, reverse=True))

    def test_잘못된_sort_파라미터_무시(self):
        """잘못된 sort 값은 latest로 대체된다"""
        response = self.client.get(self.url, {"sort": "invalid"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_페이지네이션_메타(self):
        """응답에 페이지네이션 메타 정보가 포함된다"""
        response = self.client.get(self.url, {"page_size": 5})
        pagination = response.data["pagination"]
        self.assertEqual(pagination["type"], "offset")
        self.assertEqual(pagination["per_page"], 5)
        self.assertIn("total_pages", pagination)
        self.assertIn("total_count", pagination)


# ============================================================
# 기사 상세 조회 API 테스트
# ============================================================


class ArticleDetailViewTest(TestCase):
    """GET /api/v1/articles/<article_id> 기사 상세 조회 테스트"""

    def setUp(self):
        self.client = APIClient()
        self.article = ArticleFactory(
            title="상세 조회 테스트",
            content="상세 본문 내용",
            url="https://detail.test.com/1",
        )
        self.url = reverse("articles:article-detail", args=[self.article.id])

    def test_상세_조회_성공(self):
        """기사 상세 정보를 정상적으로 조회한다"""
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        attrs = response.data["data"]["attributes"]
        self.assertEqual(attrs["title"], "상세 조회 테스트")
        self.assertEqual(attrs["content"], "상세 본문 내용")

    def test_조회수_증가(self):
        """상세 조회 시 view_count가 1 증가한다"""
        initial_count = self.article.view_count
        self.client.get(self.url)
        self.article.refresh_from_db()
        self.assertEqual(self.article.view_count, initial_count + 1)

    def test_존재하지_않는_기사_404(self):
        """존재하지 않는 기사 ID로 조회하면 404를 반환한다"""
        url = reverse("articles:article-detail", args=[99999])
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_소프트_삭제_기사_404(self):
        """소프트 삭제된 기사는 404를 반환한다"""
        self.article.deleted_at = timezone.now()
        self.article.save(update_fields=["deleted_at"])
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_인증_사용자_읽음_기록(self):
        """인증된 사용자가 조회하면 읽음 상호작용이 기록된다"""
        user = UserFactory()
        self.client.force_authenticate(user=user)
        self.client.get(self.url)
        exists = UserArticleInteraction.objects.filter(
            user=user, article=self.article, interaction_type="read"
        ).exists()
        self.assertTrue(exists)

    def test_미인증_사용자_읽음_미기록(self):
        """미인증 사용자의 조회는 읽음 상호작용을 기록하지 않는다"""
        self.client.get(self.url)
        count = UserArticleInteraction.objects.filter(
            article=self.article, interaction_type="read"
        ).count()
        self.assertEqual(count, 0)


# ============================================================
# 기사 검색 API 테스트
# ============================================================


class ArticleSearchViewTest(TestCase):
    """GET /api/v1/articles/search 기사 검색 테스트"""

    def setUp(self):
        self.client = APIClient()
        self.url = reverse("articles:article-search")

    def test_검색어_누락_시_에러(self):
        """검색어 없이 요청하면 에러를 반환한다"""
        response = self.client.get(self.url)
        self.assertIn(response.status_code, [status.HTTP_400_BAD_REQUEST, 422])

    def test_검색어_1글자_에러(self):
        """검색어가 2글자 미만이면 에러를 반환한다"""
        response = self.client.get(self.url, {"q": "A"})
        self.assertIn(response.status_code, [status.HTTP_400_BAD_REQUEST, 422])


# ============================================================
# 큐레이션 기사 API 테스트
# ============================================================


class ArticleCuratedViewTest(TestCase):
    """GET /api/v1/articles/curated 큐레이션 기사 조회 테스트"""

    def setUp(self):
        self.client = APIClient()
        self.url = reverse("articles:article-curated")

    def test_미인증_사용자_401(self):
        """미인증 사용자는 401을 반환받는다"""
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_인증_사용자_조회_성공(self):
        """인증 사용자는 큐레이션 기사를 조회할 수 있다"""
        user = UserFactory()
        self.client.force_authenticate(user=user)
        # 추천 대상 기사 생성
        ArticleFactory(url="https://curated.test/1")
        ArticleFactory(url="https://curated.test/2")
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])


# ============================================================
# 기사 생성 API 테스트
# ============================================================


class ArticleCreateViewTest(TestCase):
    """POST /api/v1/articles/create 기사 생성 테스트"""

    def setUp(self):
        self.client = APIClient()
        self.url = reverse("articles:article-create")
        self.admin = AdminUserFactory()
        self.valid_data = {
            "title": "새 기사 제목",
            "writer": "기자",
            "write_date": "2026-02-06T10:00:00+09:00",
            "category": "create_tech",
            "content": "기사 본문 내용",
            "url": "https://create.test.com/new",
        }

    def test_일반_사용자_403(self):
        """일반 사용자는 기사를 생성할 수 없다"""
        user = UserFactory()
        self.client.force_authenticate(user=user)
        response = self.client.post(self.url, self.valid_data, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_미인증_사용자_401(self):
        """미인증 사용자는 401을 반환받는다"""
        response = self.client.post(self.url, self.valid_data, format="json")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_관리자_기사_생성_성공(self):
        """관리자는 기사를 정상적으로 생성할 수 있다"""
        CategoryFactory(code="create_tech", name="기술")
        self.client.force_authenticate(user=self.admin)
        response = self.client.post(self.url, self.valid_data, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(response.data["success"])

    def test_필수_필드_누락_400(self):
        """필수 필드가 누락되면 400 에러를 반환한다"""
        self.client.force_authenticate(user=self.admin)
        response = self.client.post(
            self.url, {"title": "제목만"}, format="json"
        )
        self.assertIn(
            response.status_code,
            [status.HTTP_400_BAD_REQUEST, 422],
        )


# ============================================================
# 좋아요 API 테스트
# ============================================================


class ArticleLikeViewTest(TestCase):
    """좋아요 API 테스트"""

    def setUp(self):
        self.client = APIClient()
        self.user = UserFactory()
        self.article = ArticleFactory(url="https://like.test.com/1")
        self.url = reverse("articles:article-like", args=[self.article.id])

    def test_미인증_좋아요_401(self):
        """미인증 사용자는 좋아요할 수 없다"""
        response = self.client.post(self.url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_좋아요_추가(self):
        """인증 사용자가 좋아요를 추가한다"""
        self.client.force_authenticate(user=self.user)
        response = self.client.post(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["data"]["is_liked"])
        self.article.refresh_from_db()
        self.assertEqual(self.article.like_count, 1)

    def test_좋아요_취소(self):
        """인증 사용자가 좋아요를 취소한다"""
        self.client.force_authenticate(user=self.user)
        self.client.post(self.url)  # 좋아요 추가
        response = self.client.delete(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(response.data["data"]["is_liked"])
        self.article.refresh_from_db()
        self.assertEqual(self.article.like_count, 0)

    def test_좋아요_상태_조회(self):
        """인증 사용자가 좋아요 상태를 조회한다"""
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(response.data["data"]["is_liked"])

    def test_좋아요_후_상태_조회(self):
        """좋아요 후 상태 조회 시 True를 반환한다"""
        self.client.force_authenticate(user=self.user)
        self.client.post(self.url)
        response = self.client.get(self.url)
        self.assertTrue(response.data["data"]["is_liked"])

    def test_존재하지_않는_기사_좋아요_404(self):
        """존재하지 않는 기사에 좋아요하면 404를 반환한다"""
        self.client.force_authenticate(user=self.user)
        url = reverse("articles:article-like", args=[99999])
        response = self.client.post(url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_like_count_음수_방지(self):
        """좋아요 취소 시 like_count가 음수가 되지 않는다"""
        self.client.force_authenticate(user=self.user)
        # 좋아요 없이 바로 취소
        response = self.client.delete(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.article.refresh_from_db()
        self.assertGreaterEqual(self.article.like_count, 0)


# ============================================================
# 기사 관련 종목 조회 API 테스트
# ============================================================


class ArticleStockViewTest(TestCase):
    """GET /api/v1/articles/<article_id>/stocks 관련 종목 조회 테스트"""

    def setUp(self):
        self.client = APIClient()
        self.article = ArticleFactory(url="https://stock.test.com/1")
        self.url = reverse("articles:article-stocks", args=[self.article.id])

    def test_관련_종목_조회(self):
        """기사의 관련 종목을 조회한다 (빈 목록이어도 200)"""
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("stocks", response.data["data"])

    def test_존재하지_않는_기사_404(self):
        """존재하지 않는 기사의 종목을 조회하면 404를 반환한다"""
        url = reverse("articles:article-stocks", args=[99999])
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
