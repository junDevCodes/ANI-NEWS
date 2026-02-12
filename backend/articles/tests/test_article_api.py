from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from articles.models import Article, Category


class ArticleLikeApiTests(TestCase):
    """좋아요 API의 멱등성과 soft delete 보호를 검증합니다."""

    def setUp(self):
        self.client = APIClient()
        self.user = get_user_model().objects.create_user(
            username="tester",
            email="tester@example.com",
            password="Abcd!1234",
        )
        self.category, _ = Category.objects.get_or_create(
            code="economy",
            defaults={"name": "경제"},
        )
        self.article = Article.objects.create(
            category=self.category,
            title="테스트 기사",
            writer="기자",
            write_date=timezone.now(),
            content="본문",
            url="https://example.com/a1",
        )

    def test_deleted_article_detail_returns_404(self):
        self.article.deleted_at = timezone.now()
        self.article.save(update_fields=["deleted_at"])

        response = self.client.get(f"/api/v1/articles/{self.article.id}")

        self.assertEqual(response.status_code, 404)
        self.assertFalse(response.data["success"])

    def test_like_is_idempotent(self):
        self.client.force_authenticate(self.user)

        first = self.client.post(f"/api/v1/articles/{self.article.id}/like")
        second = self.client.post(f"/api/v1/articles/{self.article.id}/like")
        self.article.refresh_from_db()

        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(self.article.like_count, 1)

    def test_unlike_is_idempotent_and_not_negative(self):
        self.client.force_authenticate(self.user)

        self.client.post(f"/api/v1/articles/{self.article.id}/like")
        first = self.client.delete(f"/api/v1/articles/{self.article.id}/like")
        second = self.client.delete(f"/api/v1/articles/{self.article.id}/like")
        self.article.refresh_from_db()

        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(self.article.like_count, 0)

    def test_seeded_category_is_reused_without_integrity_error(self):
        """시드된 카테고리가 있어도 중복 오류 없이 재사용되어야 한다."""
        category, created = Category.objects.get_or_create(
            code="economy",
            defaults={"name": "경제"},
        )
        self.assertFalse(created)
        self.assertEqual(category.id, self.category.id)

