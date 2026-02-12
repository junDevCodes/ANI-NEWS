from django.conf import settings
from django.db import models


# ============================================================
# 1. ChatSession - AI 대화 세션
# ============================================================
class ChatSession(models.Model):
    """AI 채팅 세션 모델"""

    # 세션 소유 사용자
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='chat_sessions',
    )
    # 대화 제목 (자동 생성 또는 사용자 지정)
    title = models.CharField('대화 제목', max_length=200, default='새 대화')
    # 세션 활성화 여부
    is_active = models.BooleanField('활성화 여부', default=True)
    # 오토 컴팩트: 오래된 대화를 LLM으로 요약한 텍스트
    context_summary = models.TextField('대화 요약', blank=True, default='')
    created_at = models.DateTimeField('생성일시', auto_now_add=True)
    updated_at = models.DateTimeField('수정일시', auto_now=True)
    # 소프트 삭제일시 (null이면 삭제되지 않음)
    deleted_at = models.DateTimeField(
        '삭제일시', null=True, blank=True
    )

    class Meta:
        db_table = 'mynews_chatsession'
        ordering = ['-updated_at']
        verbose_name = '대화 세션'
        verbose_name_plural = '대화 세션 목록'

    def __str__(self):
        return f"{self.user.email} - {self.title}"


# ============================================================
# 2. ChatMessage - 대화 메시지
# ============================================================
class ChatMessage(models.Model):
    """AI 채팅 메시지 모델"""

    ROLE_CHOICES = [
        ('user', '사용자'),
        ('assistant', 'AI 어시스턴트'),
        ('system', '시스템'),
    ]

    # 메시지가 속한 세션
    session = models.ForeignKey(
        ChatSession,
        on_delete=models.CASCADE,
        related_name='messages',
    )
    # 메시지 발신 역할 (사용자 / AI / 시스템)
    role = models.CharField(
        '역할', max_length=20, choices=ROLE_CHOICES
    )
    # 메시지 본문
    content = models.TextField('내용')
    # AI 응답 시 참조한 기사 ID 목록 (JSON 배열)
    referenced_articles = models.JSONField(
        '참조 기사', default=list, blank=True
    )
    # 첨부파일 메타데이터 (이름, MIME 타입, 크기, 썸네일 등)
    attachments = models.JSONField(
        '첨부파일', default=list, blank=True,
        help_text='[{name, mime_type, size, thumbnail_base64?}]',
    )
    # AI 응답에 사용된 토큰 수
    tokens_used = models.IntegerField('토큰 사용량', default=0)
    # AI 응답의 신뢰도 점수 (0~1)
    confidence = models.DecimalField(
        '신뢰도', max_digits=5, decimal_places=4, null=True, blank=True
    )
    created_at = models.DateTimeField('생성일시', auto_now_add=True)

    class Meta:
        db_table = 'mynews_chatmessage'
        ordering = ['created_at']
        verbose_name = '대화 메시지'
        verbose_name_plural = '대화 메시지 목록'

    def __str__(self):
        return f"[{self.role}] {self.content[:50]}"
