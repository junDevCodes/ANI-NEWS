"""chat API 엔드포인트 테스트"""

from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from accounts.factories import UserFactory
from chat.factories import ChatSessionFactory, DeletedChatSessionFactory, UserMessageFactory


class ChatSessionListViewTest(TestCase):
    """GET /api/v1/chat/sessions 세션 목록 조회 테스트"""

    def setUp(self):
        self.client = APIClient()
        self.url = reverse("chat:chat-sessions")
        self.user = UserFactory()

    def test_미인증_사용자_401(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_세션_목록_조회_성공(self):
        self.client.force_authenticate(user=self.user)
        ChatSessionFactory(user=self.user, title="세션 1")
        ChatSessionFactory(user=self.user, title="세션 2")

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        self.assertEqual(len(response.data["data"]), 2)

    def test_다른_사용자_세션_미노출(self):
        other_user = UserFactory()
        ChatSessionFactory(user=other_user, title="다른 사용자 세션")
        ChatSessionFactory(user=self.user, title="내 세션")
        self.client.force_authenticate(user=self.user)

        response = self.client.get(self.url)

        self.assertEqual(len(response.data["data"]), 1)

    def test_삭제된_세션_미노출(self):
        ChatSessionFactory(user=self.user, title="활성 세션")
        DeletedChatSessionFactory(user=self.user, title="삭제된 세션")
        self.client.force_authenticate(user=self.user)

        response = self.client.get(self.url)

        self.assertEqual(len(response.data["data"]), 1)


class ChatSessionDetailViewTest(TestCase):
    """GET /api/v1/chat/sessions/<session_id> 세션 상세 조회 테스트"""

    def setUp(self):
        self.client = APIClient()
        self.user = UserFactory()
        self.session = ChatSessionFactory(user=self.user, title="상세 테스트")
        self.url = reverse("chat:chat-session-detail", args=[self.session.id])

    def test_세션_상세_조회_성공(self):
        UserMessageFactory(session=self.session, content="질문")
        self.client.force_authenticate(user=self.user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["data"]["title"], "상세 테스트")
        self.assertIn("messages", response.data["data"])

    def test_다른_사용자_세션_접근_404(self):
        other_user = UserFactory()
        self.client.force_authenticate(user=other_user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_삭제된_세션_접근_404(self):
        self.session.deleted_at = timezone.now()
        self.session.save(update_fields=["deleted_at"])
        self.client.force_authenticate(user=self.user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_존재하지_않는_세션_404(self):
        url = reverse("chat:chat-session-detail", args=[99999])
        self.client.force_authenticate(user=self.user)

        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


class ChatSessionDeleteViewTest(TestCase):
    """DELETE /api/v1/chat/sessions/<session_id>/delete 세션 삭제 테스트"""

    def setUp(self):
        self.client = APIClient()
        self.user = UserFactory()
        self.session = ChatSessionFactory(user=self.user, title="삭제 대상")
        self.url = reverse("chat:chat-session-delete", args=[self.session.id])

    def test_세션_삭제_성공(self):
        self.client.force_authenticate(user=self.user)

        response = self.client.delete(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.session.refresh_from_db()
        self.assertIsNotNone(self.session.deleted_at)
        self.assertFalse(self.session.is_active)

    def test_다른_사용자_세션_삭제_404(self):
        other_user = UserFactory()
        self.client.force_authenticate(user=other_user)

        response = self.client.delete(self.url)

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_미인증_사용자_삭제_401(self):
        response = self.client.delete(self.url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_이미_삭제된_세션_삭제시_404(self):
        self.session.deleted_at = timezone.now()
        self.session.save(update_fields=["deleted_at"])
        self.client.force_authenticate(user=self.user)

        response = self.client.delete(self.url)

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


class ChatMessageStreamErrorHandlingTest(TestCase):
    """POST /api/v1/chat/messages 스트림 오류 처리 테스트"""

    def setUp(self):
        self.client = APIClient()
        self.user = UserFactory()
        self.url = reverse("chat:chat-messages")
        self.client.force_authenticate(user=self.user)

    @patch("chat.views.LLMService.search_related_articles")
    def test_스트림_내부_예외_발생시_error_이벤트를_반환한다(self, mock_search_related_articles):
        mock_search_related_articles.side_effect = RuntimeError("테스트 예외")

        response = self.client.post(self.url, data={"message": "안녕"}, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(getattr(response, "streaming", False))

        payload = b"".join(response.streaming_content).decode("utf-8")
        self.assertIn("event: error", payload)
        self.assertIn("CHAT_STREAM_ERROR", payload)

    @patch("chat.views.LLMService.search_related_articles")
    def test_event_stream_accept_헤더로_요청해도_406이_발생하지_않는다(self, mock_search_related_articles):
        mock_search_related_articles.side_effect = RuntimeError("테스트 예외")

        response = self.client.post(
            self.url,
            data={"message": "안녕"},
            format="json",
            HTTP_ACCEPT="text/event-stream",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        payload = b"".join(response.streaming_content).decode("utf-8")
        self.assertIn("event: error", payload)
