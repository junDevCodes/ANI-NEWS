"""chat 모델 단위 테스트"""

from django.test import TestCase
from django.utils import timezone

from accounts.factories import UserFactory
from chat.factories import (
    AssistantMessageFactory,
    ChatMessageFactory,
    ChatSessionFactory,
    DeletedChatSessionFactory,
    UserMessageFactory,
)
from chat.models import ChatMessage, ChatSession


# ============================================================
# ChatSession 모델 테스트
# ============================================================


class ChatSessionModelTest(TestCase):
    """ChatSession 모델 기본 동작 검증"""

    def test_세션_생성(self):
        """채팅 세션을 정상적으로 생성한다"""
        session = ChatSessionFactory(title="테스트 세션")
        self.assertEqual(session.title, "테스트 세션")
        self.assertTrue(session.is_active)
        self.assertIsNone(session.deleted_at)

    def test_기본_제목(self):
        """기본 제목이 설정된다"""
        session = ChatSession.objects.create(
            user=UserFactory(), title="새 대화"
        )
        self.assertEqual(session.title, "새 대화")

    def test_str_반환값(self):
        """__str__은 '{email} - {title}' 형식을 반환한다"""
        user = UserFactory(email="chat@test.com")
        session = ChatSessionFactory(user=user, title="테스트")
        self.assertIn("chat@test.com", str(session))
        self.assertIn("테스트", str(session))

    def test_소프트_삭제(self):
        """deleted_at을 설정하면 소프트 삭제 상태가 된다"""
        session = ChatSessionFactory()
        session.deleted_at = timezone.now()
        session.is_active = False
        session.save(update_fields=["deleted_at", "is_active"])
        session.refresh_from_db()
        self.assertIsNotNone(session.deleted_at)
        self.assertFalse(session.is_active)

    def test_사용자_삭제시_연쇄_삭제(self):
        """사용자 삭제 시 세션도 함께 삭제된다"""
        session = ChatSessionFactory()
        user_id = session.user.id
        session.user.delete()
        self.assertFalse(ChatSession.objects.filter(user_id=user_id).exists())

    def test_기본_정렬_updated_at_내림차순(self):
        """세션은 updated_at 내림차순으로 정렬된다"""
        user = UserFactory()
        s1 = ChatSessionFactory(user=user, title="먼저")
        s2 = ChatSessionFactory(user=user, title="나중에")
        # updated_at이 동일할 수 있으므로 s2의 updated_at을 수동으로 업데이트
        from datetime import timedelta
        ChatSession.objects.filter(pk=s2.pk).update(
            updated_at=timezone.now() + timedelta(seconds=10)
        )
        sessions = list(ChatSession.objects.filter(user=user))
        # 나중에 갱신된 세션이 먼저 나옴
        self.assertEqual(sessions[0].title, "나중에")

    def test_삭제된_세션_팩토리(self):
        """DeletedChatSessionFactory로 삭제된 세션을 생성한다"""
        session = DeletedChatSessionFactory()
        self.assertIsNotNone(session.deleted_at)


# ============================================================
# ChatMessage 모델 테스트
# ============================================================


class ChatMessageModelTest(TestCase):
    """ChatMessage 모델 기본 동작 검증"""

    def test_사용자_메시지_생성(self):
        """사용자 메시지를 생성한다"""
        msg = UserMessageFactory(content="안녕하세요")
        self.assertEqual(msg.role, "user")
        self.assertEqual(msg.content, "안녕하세요")

    def test_어시스턴트_메시지_생성(self):
        """어시스턴트 메시지를 생성한다"""
        msg = AssistantMessageFactory(content="도움을 드리겠습니다")
        self.assertEqual(msg.role, "assistant")
        self.assertGreater(msg.tokens_used, 0)

    def test_str_반환값(self):
        """__str__은 '[role] content 앞부분' 형식을 반환한다"""
        msg = UserMessageFactory(content="테스트 메시지입니다")
        self.assertIn("[user]", str(msg))
        self.assertIn("테스트", str(msg))

    def test_기본_정렬_created_at_오름차순(self):
        """메시지는 created_at 오름차순으로 정렬된다"""
        session = ChatSessionFactory()
        m1 = UserMessageFactory(session=session, content="첫 번째")
        m2 = AssistantMessageFactory(session=session, content="두 번째")
        messages = list(ChatMessage.objects.filter(session=session))
        self.assertEqual(messages[0].content, "첫 번째")
        self.assertEqual(messages[1].content, "두 번째")

    def test_referenced_articles_기본값_빈_리스트(self):
        """referenced_articles의 기본값은 빈 리스트이다"""
        msg = ChatMessageFactory()
        self.assertEqual(msg.referenced_articles, [])

    def test_referenced_articles_JSON_저장(self):
        """referenced_articles에 JSON 데이터를 저장할 수 있다"""
        refs = [{"id": 1, "title": "기사 제목"}]
        msg = ChatMessageFactory(referenced_articles=refs)
        msg.refresh_from_db()
        self.assertEqual(len(msg.referenced_articles), 1)
        self.assertEqual(msg.referenced_articles[0]["id"], 1)

    def test_세션_삭제시_연쇄_삭제(self):
        """세션 삭제 시 메시지도 함께 삭제된다"""
        session = ChatSessionFactory()
        UserMessageFactory(session=session)
        AssistantMessageFactory(session=session)
        session_id = session.id
        session.delete()
        self.assertFalse(ChatMessage.objects.filter(session_id=session_id).exists())

    def test_tokens_used_기본값(self):
        """tokens_used 기본값은 0이다"""
        msg = UserMessageFactory()
        self.assertEqual(msg.tokens_used, 0)
