from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from articles.models import Article, Category
from chat.models import ChatSession


class ChatApiSecurityTests(TestCase):
    """채팅 API의 권한 누수와 예외 입력 방어를 검증한다."""

    def setUp(self):
        self.client = APIClient()
        self.user_a = get_user_model().objects.create_user(
            username="user_a",
            email="user_a@example.com",
            password="Abcd!1234",
        )
        self.user_b = get_user_model().objects.create_user(
            username="user_b",
            email="user_b@example.com",
            password="Abcd!1234",
        )
        self.session_a = ChatSession.objects.create(user=self.user_a, title="사용자A 세션")
        self.category, _ = Category.objects.get_or_create(
            code="economy",
            defaults={"name": "경제"},
        )
        self.article = Article.objects.create(
            category=self.category,
            title="테스트 기사",
            writer="기자",
            write_date=timezone.now(),
            content="기사 본문",
            url="https://example.com/chat-article",
        )

    def test_session_detail_blocks_other_user_access(self):
        self.client.force_authenticate(self.user_b)

        response = self.client.get(f"/api/v1/chat/sessions/{self.session_a.id}")

        self.assertEqual(response.status_code, 404)
        self.assertFalse(response.data["success"])

    def test_article_chat_blocks_soft_deleted_article(self):
        self.article.deleted_at = timezone.now()
        self.article.save(update_fields=["deleted_at"])
        self.client.force_authenticate(self.user_a)

        response = self.client.post(
            f"/api/v1/chat/articles/{self.article.id}/messages",
            data={"message": "요약해줘"},
            format="json",
        )

        self.assertEqual(response.status_code, 404)
        self.assertFalse(response.data["success"])

    def test_chat_message_validation_error_for_empty_payload(self):
        self.client.force_authenticate(self.user_a)

        response = self.client.post("/api/v1/chat/messages", data={}, format="json")

        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.data["success"])
        self.assertEqual(response.data["error"]["code"], "VALIDATION_ERROR")

    def test_seeded_category_is_reused_without_integrity_error(self):
        """시드된 카테고리와 충돌하지 않고 기존 레코드를 재사용해야 한다."""
        category, created = Category.objects.get_or_create(
            code="economy",
            defaults={"name": "경제"},
        )
        self.assertFalse(created)
        self.assertEqual(category.id, self.category.id)
