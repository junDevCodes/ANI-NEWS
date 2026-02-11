"""
chat 앱 시리얼라이저 모듈

채팅 메시지 요청/응답, 세션 관련 시리얼라이저를 정의합니다.
"""

from rest_framework import serializers


# ============================================================
# 채팅 메시지 요청 시리얼라이저
# ============================================================

class ChatMessageRequestSerializer(serializers.Serializer):
    """채팅 메시지 요청 시리얼라이저"""

    message = serializers.CharField(
        max_length=2000,
        help_text='사용자 메시지 (최대 2000자)',
    )
    session_id = serializers.IntegerField(
        required=False,
        allow_null=True,
        default=None,
        help_text='기존 세션 ID (없으면 새 세션 생성)',
    )
    context = serializers.CharField(
        required=False,
        allow_blank=True,
        default='',
        help_text='추가 컨텍스트 정보',
    )


# ============================================================
# 채팅 메시지 시리얼라이저
# ============================================================

class ChatMessageSerializer(serializers.Serializer):
    """채팅 메시지 시리얼라이저"""

    id = serializers.IntegerField(read_only=True)
    role = serializers.CharField(read_only=True)
    content = serializers.CharField(read_only=True)
    referenced_articles = serializers.ListField(
        child=serializers.DictField(),
        read_only=True,
        default=[],
    )
    tokens_used = serializers.IntegerField(
        read_only=True, default=0
    )
    confidence = serializers.FloatField(
        read_only=True, default=0.0
    )
    created_at = serializers.DateTimeField(read_only=True)


# ============================================================
# 채팅 세션 목록 시리얼라이저
# ============================================================

class ChatSessionListSerializer(serializers.Serializer):
    """채팅 세션 목록 시리얼라이저

    주의: message_count는 뷰에서 annotate()로 주입된 값을 사용한다.
    직접 .count()를 호출하면 N+1 쿼리가 발생하므로 annotated 필드를 우선 사용.
    """

    id = serializers.IntegerField(read_only=True)
    title = serializers.CharField(read_only=True)
    is_active = serializers.BooleanField(read_only=True)
    message_count = serializers.SerializerMethodField()
    created_at = serializers.DateTimeField(read_only=True)
    updated_at = serializers.DateTimeField(read_only=True)

    def get_message_count(self, obj):
        """세션의 메시지 수를 반환 (annotated 필드 우선 사용)"""
        # annotate(message_count=Count(...))로 주입된 경우
        annotated = getattr(obj, '_message_count', None)
        if annotated is not None:
            return annotated
        # fallback: 직접 카운트 (annotate 미사용 시)
        if hasattr(obj, 'messages'):
            return obj.messages.count()
        if hasattr(obj, 'chatmessage_set'):
            return obj.chatmessage_set.count()
        return 0


# ============================================================
# 채팅 세션 상세 시리얼라이저
# ============================================================

class ChatSessionDetailSerializer(serializers.Serializer):
    """채팅 세션 상세 시리얼라이저 (메시지 포함)"""

    id = serializers.IntegerField(read_only=True)
    title = serializers.CharField(read_only=True)
    is_active = serializers.BooleanField(read_only=True)
    messages = serializers.SerializerMethodField()
    created_at = serializers.DateTimeField(read_only=True)
    updated_at = serializers.DateTimeField(read_only=True)

    def get_messages(self, obj):
        """세션의 모든 메시지를 반환"""
        if hasattr(obj, 'messages'):
            messages = obj.messages.all().order_by('created_at')
        elif hasattr(obj, 'chatmessage_set'):
            messages = obj.chatmessage_set.all().order_by('created_at')
        else:
            return []

        return ChatMessageSerializer(messages, many=True).data
