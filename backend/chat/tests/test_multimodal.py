"""멀티모달 채팅 기능 테스트

TASK-A1: ChatMessage attachments JSONField
TASK-A2: LLMService 멀티모달 스트리밍
TASK-A3: MultimodalChatRequestSerializer 유효성 검증
TASK-A4: MultimodalChatView SSE 엔드포인트
TASK-A5: ChatMessageSerializer attachments 필드
"""

import io
import json
from unittest.mock import MagicMock, patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from accounts.factories import UserFactory
from chat.factories import ChatMessageFactory, ChatSessionFactory
from chat.models import ChatMessage
from chat.serializers import (
    ALLOWED_MIME_TYPES,
    MAX_FILES_PER_MESSAGE,
    ChatMessageSerializer,
    MultimodalChatRequestSerializer,
    validate_uploaded_file,
)
from chat.services.openai_service import LLMService


# ============================================================
# TASK-A1: ChatMessage.attachments JSONField 테스트
# ============================================================

class ChatMessageAttachmentsTest(TestCase):
    """ChatMessage attachments JSONField 테스트"""

    def test_기본값_빈_리스트(self):
        """attachments 기본값은 빈 리스트여야 한다."""
        msg = ChatMessageFactory()
        msg.refresh_from_db()
        self.assertEqual(msg.attachments, [])

    def test_첨부파일_메타데이터_저장_조회(self):
        """attachments JSON 데이터가 정상 저장/조회되어야 한다."""
        meta = [
            {"name": "test.jpg", "mime_type": "image/jpeg", "size": 1024},
            {"name": "doc.pdf", "mime_type": "application/pdf", "size": 2048, "thumbnail_base64": "abc123"},
        ]
        msg = ChatMessageFactory(attachments=meta)
        msg.refresh_from_db()
        self.assertEqual(len(msg.attachments), 2)
        self.assertEqual(msg.attachments[0]["name"], "test.jpg")
        self.assertEqual(msg.attachments[1]["thumbnail_base64"], "abc123")


# ============================================================
# TASK-A2: LLMService 멀티모달 스트리밍 테스트
# ============================================================

class LLMServiceMultimodalTest(TestCase):
    """LLMService.generate_multimodal_stream 테스트"""

    def setUp(self):
        self.service = LLMService()
        self.service.api_key = "test-api-key"

    def _make_file(self, name, content, content_type):
        """테스트용 업로드 파일 생성"""
        return SimpleUploadedFile(name, content, content_type=content_type)

    @patch("chat.services.openai_service.LLMService._stream_gemini_multimodal")
    def test_이미지_파일_스트리밍(self, mock_stream):
        """이미지 파일로 멀티모달 스트리밍이 동작해야 한다."""
        mock_stream.return_value = iter(["분석", " 결과"])
        img = self._make_file("test.jpg", b"\xff\xd8\xff\xe0", "image/jpeg")

        result = list(self.service.generate_multimodal_stream("이미지를 분석해줘", [img]))
        self.assertEqual(result, ["분석", " 결과"])
        mock_stream.assert_called_once()

    @patch("chat.services.openai_service.LLMService._stream_gemini_multimodal")
    def test_PDF_파일_스트리밍(self, mock_stream):
        """PDF 파일로 멀티모달 스트리밍이 동작해야 한다."""
        mock_stream.return_value = iter(["요약"])
        pdf = self._make_file("doc.pdf", b"%PDF-1.4", "application/pdf")

        result = list(self.service.generate_multimodal_stream("PDF를 요약해줘", [pdf]))
        self.assertEqual(result, ["요약"])

    @patch("chat.services.openai_service.LLMService._stream_gemini_multimodal")
    def test_텍스트_파일_스트리밍(self, mock_stream):
        """텍스트 파일로 멀티모달 스트리밍이 동작해야 한다."""
        mock_stream.return_value = iter(["내용"])
        txt = self._make_file("note.txt", "테스트 텍스트".encode("utf-8"), "text/plain")

        result = list(self.service.generate_multimodal_stream("파일 내용을 분석해줘", [txt]))
        self.assertEqual(result, ["내용"])

    @patch("chat.services.openai_service.LLMService._stream_gemini_multimodal")
    def test_복수_파일_스트리밍(self, mock_stream):
        """여러 파일 동시 전송이 동작해야 한다."""
        mock_stream.return_value = iter(["결과1", "결과2"])
        img = self._make_file("a.png", b"\x89PNG", "image/png")
        txt = self._make_file("b.txt", b"hello", "text/plain")

        result = list(self.service.generate_multimodal_stream("분석해줘", [img, txt]))
        self.assertEqual(len(result), 2)

    def test_서킷브레이커_오픈시_폴백(self):
        """서킷 브레이커가 열린 상태에서 폴백 응답을 반환해야 한다."""
        # 서킷 브레이커를 열린 상태로 강제 설정
        original_state = LLMService._state
        original_count = LLMService._failure_count
        from chat.services.openai_service import CircuitState
        LLMService._state = CircuitState.OPEN
        LLMService._last_failure_time = __import__("time").time()

        try:
            img = self._make_file("test.jpg", b"\xff\xd8", "image/jpeg")
            result = list(self.service.generate_multimodal_stream("분석", [img]))
            self.assertEqual(len(result), 1)
            self.assertIn("지연", result[0])
        finally:
            LLMService._state = original_state
            LLMService._failure_count = original_count

    def test_API키_없으면_폴백(self):
        """API 키가 없으면 폴백 응답을 반환해야 한다."""
        self.service.api_key = ""
        img = self._make_file("test.jpg", b"\xff\xd8", "image/jpeg")
        result = list(self.service.generate_multimodal_stream("분석", [img]))
        self.assertEqual(len(result), 1)
        self.assertIn("지연", result[0])

    @patch("chat.services.openai_service.LLMService._stream_gemini_multimodal")
    def test_빈_질문_파일만_전송(self, mock_stream):
        """질문 없이 파일만 전송해도 동작해야 한다."""
        mock_stream.return_value = iter(["이미지 설명"])
        img = self._make_file("test.jpg", b"\xff\xd8", "image/jpeg")

        result = list(self.service.generate_multimodal_stream("", [img]))
        self.assertEqual(result, ["이미지 설명"])


# ============================================================
# TASK-A3: MultimodalChatRequestSerializer 유효성 검증 테스트
# ============================================================

class MultimodalChatRequestSerializerTest(TestCase):
    """MultimodalChatRequestSerializer 유효성 검증 테스트"""

    def _make_request(self, files=None):
        """mock request 객체 생성"""
        request = MagicMock()
        request.FILES.getlist.return_value = files or []
        return request

    def test_빈_요청_유효하지_않음(self):
        """메시지도 파일도 없는 요청은 유효하지 않아야 한다."""
        request = self._make_request()
        serializer = MultimodalChatRequestSerializer(
            data={"message": ""},
            context={"request": request},
        )
        self.assertFalse(serializer.is_valid())

    def test_지원하지_않는_MIME_타입(self):
        """지원하지 않는 MIME 타입은 거부되어야 한다."""
        from rest_framework.exceptions import ValidationError
        bad_file = SimpleUploadedFile("malware.exe", b"\x00", content_type="application/x-msdownload")
        with self.assertRaises(ValidationError):
            validate_uploaded_file(bad_file)

    def test_이미지_크기_초과(self):
        """10MB 초과 이미지는 거부되어야 한다."""
        from rest_framework.exceptions import ValidationError
        big_file = SimpleUploadedFile("huge.jpg", b"\x00" * (11 * 1024 * 1024), content_type="image/jpeg")
        with self.assertRaises(ValidationError):
            validate_uploaded_file(big_file)

    def test_파일_수_초과(self):
        """메시지당 최대 파일 수를 초과하면 유효하지 않아야 한다."""
        files = [
            SimpleUploadedFile(f"file{i}.txt", b"data", content_type="text/plain")
            for i in range(MAX_FILES_PER_MESSAGE + 1)
        ]
        request = self._make_request(files=files)
        serializer = MultimodalChatRequestSerializer(
            data={"message": "분석해줘"},
            context={"request": request},
        )
        self.assertFalse(serializer.is_valid())

    def test_유효한_요청(self):
        """메시지 + 유효한 파일 요청은 통과해야 한다."""
        files = [SimpleUploadedFile("ok.png", b"\x89PNG", content_type="image/png")]
        request = self._make_request(files=files)
        serializer = MultimodalChatRequestSerializer(
            data={"message": "이 이미지를 분석해줘"},
            context={"request": request},
        )
        self.assertTrue(serializer.is_valid(), serializer.errors)


# ============================================================
# TASK-A4: MultimodalChatView SSE 엔드포인트 테스트
# ============================================================

@override_settings(
    GEMINI_API_KEY="test-key",
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
)
class MultimodalChatViewTest(TestCase):
    """POST /api/v1/chat/messages/multimodal SSE 테스트"""

    def setUp(self):
        self.client = APIClient()
        self.url = reverse("chat:chat-messages-multimodal")
        self.user = UserFactory()

    def test_미인증_사용자_401(self):
        """인증되지 않은 사용자는 401을 받아야 한다."""
        response = self.client.post(self.url, {})
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_빈_요청_400(self):
        """메시지도 파일도 없으면 400을 받아야 한다."""
        self.client.force_authenticate(user=self.user)
        response = self.client.post(self.url, {"message": ""}, format="multipart")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    @patch("chat.services.openai_service.LLMService.generate_multimodal_stream")
    @patch("chat.services.openai_service.LLMService.count_tokens", return_value=10)
    def test_이미지_첨부_SSE_스트리밍(self, mock_count, mock_stream):
        """이미지 첨부 시 SSE 스트리밍 응답을 반환해야 한다."""
        mock_stream.return_value = iter(["분석 ", "결과"])

        self.client.force_authenticate(user=self.user)

        jpeg_data = b'\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00'
        img = SimpleUploadedFile("test.jpg", jpeg_data, content_type="image/jpeg")

        response = self.client.post(
            self.url,
            {"message": "이미지를 분석해줘", "files": img},
            format="multipart",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response["Content-Type"], "text/event-stream")

        content = b"".join(response.streaming_content).decode("utf-8")
        self.assertIn("event: ack", content)
        self.assertIn("event: attachments", content)
        self.assertIn("event: token", content)
        self.assertIn("event: done", content)

    @patch("chat.services.openai_service.LLMService.generate_multimodal_stream")
    @patch("chat.services.openai_service.LLMService.count_tokens", return_value=5)
    def test_기존_세션에_멀티모달_메시지(self, mock_count, mock_stream):
        """기존 세션에 멀티모달 메시지를 전송할 수 있어야 한다."""
        mock_stream.return_value = iter(["응답"])

        session = ChatSessionFactory(user=self.user)
        self.client.force_authenticate(user=self.user)

        txt = SimpleUploadedFile("data.txt", b"some text", content_type="text/plain")
        response = self.client.post(
            self.url,
            {"message": "분석해줘", "session_id": session.id, "files": txt},
            format="multipart",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        content = b"".join(response.streaming_content).decode("utf-8")
        self.assertNotIn("session_created", content)

    @patch("chat.services.openai_service.LLMService.generate_multimodal_stream")
    @patch("chat.services.openai_service.LLMService.count_tokens", return_value=3)
    def test_파일만_전송_메시지_없음(self, mock_count, mock_stream):
        """메시지 없이 파일만 전송해도 동작해야 한다."""
        mock_stream.return_value = iter(["파일 내용"])

        self.client.force_authenticate(user=self.user)
        img = SimpleUploadedFile("photo.png", b"\x89PNG\r\n", content_type="image/png")

        response = self.client.post(
            self.url,
            {"files": img},
            format="multipart",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        content = b"".join(response.streaming_content).decode("utf-8")
        self.assertIn("event: done", content)

    @patch("chat.services.openai_service.LLMService.generate_multimodal_stream")
    @patch("chat.services.openai_service.LLMService.count_tokens", return_value=2)
    def test_첨부파일_메타데이터_DB_저장(self, mock_count, mock_stream):
        """첨부파일 메타데이터가 ChatMessage에 저장되어야 한다."""
        mock_stream.return_value = iter(["OK"])

        self.client.force_authenticate(user=self.user)
        txt = SimpleUploadedFile("note.txt", b"hello world", content_type="text/plain")

        response = self.client.post(
            self.url,
            {"message": "분석", "files": txt},
            format="multipart",
        )
        b"".join(response.streaming_content)

        user_msg = ChatMessage.objects.filter(role="user").first()
        self.assertIsNotNone(user_msg)
        self.assertEqual(len(user_msg.attachments), 1)
        self.assertEqual(user_msg.attachments[0]["name"], "note.txt")
        self.assertEqual(user_msg.attachments[0]["mime_type"], "text/plain")

    def test_존재하지_않는_세션_에러(self):
        """존재하지 않는 세션 ID로 요청하면 에러를 반환해야 한다."""
        self.client.force_authenticate(user=self.user)
        txt = SimpleUploadedFile("a.txt", b"data", content_type="text/plain")

        response = self.client.post(
            self.url,
            {"message": "분석", "session_id": 99999, "files": txt},
            format="multipart",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        content = b"".join(response.streaming_content).decode("utf-8")
        self.assertIn("CHAT_SESSION_NOT_FOUND", content)

    @patch("chat.services.openai_service.LLMService.generate_multimodal_stream")
    def test_LLM_예외_시_에러_이벤트(self, mock_stream):
        """LLM 호출 중 예외 발생 시 error 이벤트를 반환해야 한다."""
        mock_stream.side_effect = Exception("API error")

        self.client.force_authenticate(user=self.user)
        img = SimpleUploadedFile("fail.jpg", b"\xff\xd8", content_type="image/jpeg")

        response = self.client.post(
            self.url,
            {"message": "분석", "files": img},
            format="multipart",
        )
        content = b"".join(response.streaming_content).decode("utf-8")
        self.assertIn("CHAT_STREAM_ERROR", content)


# ============================================================
# TASK-A5: ChatMessageSerializer.attachments 필드 테스트
# ============================================================

class ChatMessageSerializerAttachmentsTest(TestCase):
    """ChatMessageSerializer에 attachments 필드가 포함되어야 한다."""

    def test_시리얼라이저_attachments_포함(self):
        """세션 상세 조회 시 메시지에 attachments 필드가 포함되어야 한다."""
        meta = [{"name": "img.jpg", "mime_type": "image/jpeg", "size": 500}]
        msg = ChatMessageFactory(attachments=meta)
        msg.refresh_from_db()

        data = ChatMessageSerializer(msg).data
        self.assertIn("attachments", data)
        self.assertEqual(len(data["attachments"]), 1)
        self.assertEqual(data["attachments"][0]["name"], "img.jpg")
