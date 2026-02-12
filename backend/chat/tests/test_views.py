"""chat API 엔드포인트 테스트"""

import json
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from accounts.factories import UserFactory
from chat.factories import ChatSessionFactory, DeletedChatSessionFactory, UserMessageFactory
from chat.services.hybrid_search import SearchResult
from chat.services.intent_classifier import ClassifiedIntent, IntentType
from chat.views import (
    DEFAULT_REFERENCE_ARTICLES,
    MAX_REFERENCE_ARTICLES,
    _extract_requested_article_limit,
)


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

    @patch("chat.views.IntentClassifier.classify")
    def test_스트림_내부_예외_발생시_error_이벤트를_반환한다(self, mock_classify):
        mock_classify.side_effect = RuntimeError("테스트 예외")

        response = self.client.post(self.url, data={"message": "안녕"}, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(getattr(response, "streaming", False))

        payload = b"".join(response.streaming_content).decode("utf-8")
        self.assertIn("event: error", payload)
        self.assertIn("CHAT_STREAM_ERROR", payload)

    @patch("chat.views.IntentClassifier.classify")
    def test_event_stream_accept_헤더로_요청해도_406이_발생하지_않는다(self, mock_classify):
        mock_classify.side_effect = RuntimeError("테스트 예외")

        response = self.client.post(
            self.url,
            data={"message": "안녕"},
            format="json",
            HTTP_ACCEPT="text/event-stream",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        payload = b"".join(response.streaming_content).decode("utf-8")
        self.assertIn("event: error", payload)


class ChatRequestedArticleLimitParserTest(TestCase):
    """사용자 문장에서 요청 개수 파싱을 검증한다."""

    def test_요청_개수가_없으면_기본값을_사용한다(self):
        result = _extract_requested_article_limit("오늘 주요 이슈 알려줘")
        self.assertEqual(result, DEFAULT_REFERENCE_ARTICLES)

    def test_요청_개수가_있으면_개수를_반영한다(self):
        result = _extract_requested_article_limit(
            "주요 이슈 3개만 가져와 더 말고 덜도 말고 딱 3개 링크만",
        )
        self.assertEqual(result, 3)

    def test_요청_개수가_상한을_초과하면_최대값으로_제한한다(self):
        result = _extract_requested_article_limit("주요 뉴스 99개만")
        self.assertEqual(result, MAX_REFERENCE_ARTICLES)


class ChatReferenceLimitStreamTest(TestCase):
    """SSE reference 이벤트가 요청 개수만큼만 전송되는지 검증한다."""

    def setUp(self):
        self.client = APIClient()
        self.user = UserFactory()
        self.url = reverse("chat:chat-messages")
        self.client.force_authenticate(user=self.user)

    @patch("chat.views.LLMService.generate_stream")
    @patch("chat.views.LLMService.get_user_preferences")
    @patch("chat.views._get_user_preference_dict")
    @patch("chat.views.HybridSearchService.search")
    @patch("chat.views.IntentClassifier.classify")
    def test_3개만_요청하면_reference_이벤트도_3개만_전송한다(
        self,
        mock_classify,
        mock_search,
        mock_user_pref,
        mock_get_user_preferences,
        mock_generate_stream,
    ):
        mock_classify.return_value = ClassifiedIntent(
            intent=IntentType.NEWS_SEARCH,
            keywords=["경제"],
            confidence=0.95,
        )
        mock_search.return_value = [
            SearchResult(
                id=str(i),
                title=f"테스트 기사 {i}",
                summary=f"요약 {i}",
                content=f"본문 {i}",
                url=f"https://example.com/{i}",
                category="economy",
                source="테스트뉴스",
                write_date=f"2026-02-0{i}",
                keywords=["경제"],
                rrf_score=0.03 + (0.001 * i),
            )
            for i in range(1, 7)
        ]
        mock_user_pref.return_value = {}
        mock_get_user_preferences.return_value = ""
        mock_generate_stream.return_value = iter(["답변", "입니다"])

        response = self.client.post(
            self.url,
            data={"message": "주요 이슈 3개만 가져와"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        payload = b"".join(response.streaming_content).decode("utf-8")
        reference_events = 0
        done_articles_count = None
        for line in payload.split("\n"):
            if line.startswith("event: reference"):
                reference_events += 1
            if line.startswith("data: ") and '"articles_count"' in line:
                done_data = json.loads(line.replace("data: ", "", 1))
                done_articles_count = done_data.get("articles_count")

        self.assertEqual(reference_events, 3)
        self.assertEqual(done_articles_count, 3)
