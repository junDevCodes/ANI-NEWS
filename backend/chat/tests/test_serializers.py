"""chat 시리얼라이저 단위 테스트"""

from django.test import TestCase

from chat.factories import (
    AssistantMessageFactory,
    ChatSessionFactory,
    UserMessageFactory,
)
from chat.serializers import (
    ChatMessageRequestSerializer,
    ChatMessageSerializer,
    ChatSessionDetailSerializer,
    ChatSessionListSerializer,
)


# ============================================================
# ChatMessageRequestSerializer 테스트
# ============================================================


class ChatMessageRequestSerializerTest(TestCase):
    """ChatMessageRequestSerializer 검증"""

    def test_유효한_메시지(self):
        """message만 있으면 검증이 통과한다"""
        serializer = ChatMessageRequestSerializer(data={"message": "안녕하세요"})
        self.assertTrue(serializer.is_valid())

    def test_메시지_필수(self):
        """message가 없으면 검증 실패"""
        serializer = ChatMessageRequestSerializer(data={})
        self.assertFalse(serializer.is_valid())
        self.assertIn("message", serializer.errors)

    def test_빈_메시지_실패(self):
        """빈 메시지는 검증 실패"""
        serializer = ChatMessageRequestSerializer(data={"message": ""})
        self.assertFalse(serializer.is_valid())

    def test_session_id_선택적(self):
        """session_id는 선택적이다"""
        serializer = ChatMessageRequestSerializer(
            data={"message": "테스트", "session_id": 1}
        )
        self.assertTrue(serializer.is_valid())
        self.assertEqual(serializer.validated_data["session_id"], 1)

    def test_session_id_기본값_None(self):
        """session_id 생략 시 기본값은 None이다"""
        serializer = ChatMessageRequestSerializer(data={"message": "테스트"})
        self.assertTrue(serializer.is_valid())
        self.assertIsNone(serializer.validated_data.get("session_id"))


# ============================================================
# ChatMessageSerializer 테스트
# ============================================================


class ChatMessageSerializerTest(TestCase):
    """ChatMessageSerializer 검증"""

    def test_사용자_메시지_직렬화(self):
        """사용자 메시지를 정상 직렬화한다"""
        msg = UserMessageFactory(content="직렬화 테스트")
        data = ChatMessageSerializer(msg).data
        self.assertEqual(data["role"], "user")
        self.assertEqual(data["content"], "직렬화 테스트")
        self.assertIn("id", data)
        self.assertIn("created_at", data)

    def test_어시스턴트_메시지_직렬화(self):
        """어시스턴트 메시지의 tokens_used가 포함된다"""
        msg = AssistantMessageFactory(tokens_used=150)
        data = ChatMessageSerializer(msg).data
        self.assertEqual(data["role"], "assistant")
        self.assertEqual(data["tokens_used"], 150)


# ============================================================
# ChatSessionListSerializer 테스트
# ============================================================


class ChatSessionListSerializerTest(TestCase):
    """ChatSessionListSerializer 검증"""

    def test_세션_목록_직렬화(self):
        """세션 목록에 필수 필드가 포함된다"""
        session = ChatSessionFactory(title="목록 테스트")
        data = ChatSessionListSerializer(session).data
        self.assertEqual(data["title"], "목록 테스트")
        self.assertIn("id", data)
        self.assertIn("is_active", data)
        self.assertIn("message_count", data)
        self.assertIn("created_at", data)

    def test_message_count(self):
        """message_count가 실제 메시지 수를 반환한다"""
        session = ChatSessionFactory()
        UserMessageFactory(session=session)
        AssistantMessageFactory(session=session)
        data = ChatSessionListSerializer(session).data
        self.assertEqual(data["message_count"], 2)


# ============================================================
# ChatSessionDetailSerializer 테스트
# ============================================================


class ChatSessionDetailSerializerTest(TestCase):
    """ChatSessionDetailSerializer 검증"""

    def test_세션_상세_메시지_포함(self):
        """상세 시리얼라이저에 메시지 목록이 포함된다"""
        session = ChatSessionFactory()
        UserMessageFactory(session=session, content="사용자 질문")
        AssistantMessageFactory(session=session, content="AI 답변")
        data = ChatSessionDetailSerializer(session).data
        self.assertEqual(len(data["messages"]), 2)
        self.assertEqual(data["messages"][0]["content"], "사용자 질문")
        self.assertEqual(data["messages"][1]["content"], "AI 답변")
