"""chat 앱 모델 팩토리"""

import factory

from accounts.factories import UserFactory
from chat.models import ChatMessage, ChatSession


class ChatSessionFactory(factory.django.DjangoModelFactory):
    """채팅 세션 팩토리"""

    class Meta:
        model = ChatSession

    user = factory.SubFactory(UserFactory)
    title = factory.Sequence(lambda n: f"대화 세션 {n}")
    is_active = True


class DeletedChatSessionFactory(ChatSessionFactory):
    """소프트 삭제된 채팅 세션 팩토리"""

    deleted_at = factory.LazyFunction(__import__("django.utils.timezone", fromlist=["now"]).now)


class ChatMessageFactory(factory.django.DjangoModelFactory):
    """채팅 메시지 팩토리"""

    class Meta:
        model = ChatMessage

    session = factory.SubFactory(ChatSessionFactory)
    role = "user"
    content = factory.Faker("sentence", locale="ko_KR")
    tokens_used = 0


class UserMessageFactory(ChatMessageFactory):
    """사용자 메시지 팩토리"""

    role = "user"


class AssistantMessageFactory(ChatMessageFactory):
    """AI 어시스턴트 메시지 팩토리"""

    role = "assistant"
    tokens_used = factory.Faker("random_int", min=50, max=500)
    confidence = factory.Faker(
        "pydecimal", left_digits=0, right_digits=4, min_value=0, max_value=1
    )
