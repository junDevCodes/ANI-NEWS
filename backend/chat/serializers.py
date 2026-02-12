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
# 멀티모달 첨부파일 관련 상수
# ============================================================

ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/gif", "image/webp"}
ALLOWED_PDF_TYPES = {"application/pdf"}
ALLOWED_TEXT_TYPES = {"text/plain", "text/csv", "text/markdown", "application/json"}
ALLOWED_MIME_TYPES = ALLOWED_IMAGE_TYPES | ALLOWED_PDF_TYPES | ALLOWED_TEXT_TYPES

MAX_IMAGE_SIZE = 10 * 1024 * 1024   # 10MB
MAX_PDF_SIZE = 20 * 1024 * 1024     # 20MB
MAX_TEXT_SIZE = 5 * 1024 * 1024      # 5MB
MAX_FILES_PER_MESSAGE = 5


def validate_uploaded_file(uploaded_file):
    """첨부파일 MIME 타입 및 크기를 검증한다."""
    mime = getattr(uploaded_file, 'content_type', '')
    size = getattr(uploaded_file, 'size', 0)

    if mime not in ALLOWED_MIME_TYPES:
        raise serializers.ValidationError(
            f"지원하지 않는 파일 형식입니다: {mime}"
        )

    if mime in ALLOWED_IMAGE_TYPES and size > MAX_IMAGE_SIZE:
        raise serializers.ValidationError(
            f"이미지 파일 크기가 10MB를 초과합니다 ({size} bytes)"
        )
    elif mime in ALLOWED_PDF_TYPES and size > MAX_PDF_SIZE:
        raise serializers.ValidationError(
            f"PDF 파일 크기가 20MB를 초과합니다 ({size} bytes)"
        )
    elif mime in ALLOWED_TEXT_TYPES and size > MAX_TEXT_SIZE:
        raise serializers.ValidationError(
            f"텍스트 파일 크기가 5MB를 초과합니다 ({size} bytes)"
        )

    return uploaded_file


class MultimodalChatRequestSerializer(serializers.Serializer):
    """멀티모달 채팅 요청 시리얼라이저 (첨부파일 포함)"""

    message = serializers.CharField(
        max_length=2000,
        required=False,
        allow_blank=True,
        default='',
        help_text='사용자 메시지 (첨부파일만 전송 시 빈 문자열 허용)',
    )
    session_id = serializers.IntegerField(
        required=False,
        allow_null=True,
        default=None,
        help_text='기존 세션 ID (없으면 새 세션 생성)',
    )

    def validate(self, attrs):
        """메시지 또는 파일 중 하나는 반드시 존재해야 한다."""
        request = self.context.get('request')
        files = request.FILES.getlist('files') if request else []

        if not attrs.get('message', '').strip() and not files:
            raise serializers.ValidationError(
                "메시지 또는 첨부파일 중 하나는 반드시 포함해야 합니다."
            )

        if len(files) > MAX_FILES_PER_MESSAGE:
            raise serializers.ValidationError(
                f"첨부파일은 최대 {MAX_FILES_PER_MESSAGE}개까지 가능합니다."
            )

        # 각 파일 유효성 검증
        for f in files:
            validate_uploaded_file(f)

        return attrs


# ============================================================
# 채팅 메시지 시리얼라이저
# ============================================================

class ChatMessageSerializer(serializers.Serializer):
    """채팅 메시지 시리얼라이저"""

    id = serializers.IntegerField(read_only=True, help_text='메시지 고유 ID')
    role = serializers.CharField(
        read_only=True,
        help_text='메시지 역할 (user: 사용자, assistant: AI, system: 시스템)',
    )
    content = serializers.CharField(read_only=True, help_text='메시지 내용')
    referenced_articles = serializers.ListField(
        child=serializers.DictField(),
        read_only=True,
        default=[],
        help_text='참조 기사 목록 [{id, title, url, source_name}, ...]',
    )
    attachments = serializers.ListField(
        child=serializers.DictField(),
        read_only=True,
        default=[],
        help_text='첨부파일 메타데이터 [{name, mime_type, size, thumbnail_base64?}, ...]',
    )
    tokens_used = serializers.IntegerField(
        read_only=True, default=0,
        help_text='사용된 토큰 수 (입력+출력 합산)',
    )
    confidence = serializers.FloatField(
        read_only=True, default=0.0,
        help_text='응답 신뢰도 (0.0~1.0)',
    )
    created_at = serializers.DateTimeField(
        read_only=True,
        help_text='메시지 생성 일시 (ISO 8601)',
    )


# ============================================================
# 채팅 세션 목록 시리얼라이저
# ============================================================

class ChatSessionListSerializer(serializers.Serializer):
    """채팅 세션 목록 시리얼라이저

    주의: message_count는 뷰에서 annotate()로 주입된 값을 사용한다.
    직접 .count()를 호출하면 N+1 쿼리가 발생하므로 annotated 필드를 우선 사용.
    """

    id = serializers.IntegerField(read_only=True, help_text='세션 고유 ID')
    title = serializers.CharField(read_only=True, help_text='세션 제목 (첫 메시지 기반 자동 생성)')
    is_active = serializers.BooleanField(read_only=True, help_text='세션 활성 상태')
    message_count = serializers.SerializerMethodField(help_text='세션 내 메시지 수')
    created_at = serializers.DateTimeField(read_only=True, help_text='세션 생성 일시 (ISO 8601)')
    updated_at = serializers.DateTimeField(read_only=True, help_text='마지막 메시지 일시 (ISO 8601)')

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

    id = serializers.IntegerField(read_only=True, help_text='세션 고유 ID')
    title = serializers.CharField(read_only=True, help_text='세션 제목')
    is_active = serializers.BooleanField(read_only=True, help_text='세션 활성 상태')
    messages = serializers.SerializerMethodField(help_text='세션 내 전체 메시지 목록')
    created_at = serializers.DateTimeField(read_only=True, help_text='세션 생성 일시 (ISO 8601)')
    updated_at = serializers.DateTimeField(read_only=True, help_text='마지막 메시지 일시 (ISO 8601)')

    def get_messages(self, obj):
        """세션의 모든 메시지를 반환"""
        if hasattr(obj, 'messages'):
            messages = obj.messages.all().order_by('created_at')
        elif hasattr(obj, 'chatmessage_set'):
            messages = obj.chatmessage_set.all().order_by('created_at')
        else:
            return []

        return ChatMessageSerializer(messages, many=True).data
