"""
chat 앱 URL 설정

AI 챗봇 및 세션 관리 API 엔드포인트를 정의합니다.
"""

from django.urls import path

from chat.views import (
    ArticleChatView,
    ChatMessageView,
    ChatSessionDeleteView,
    ChatSessionDetailView,
    ChatSessionListView,
    MultimodalChatView,
)

app_name = 'chat'

urlpatterns = [
    # 글로벌 챗봇 메시지 (SSE 스트리밍)
    path('messages', ChatMessageView.as_view(), name='chat-messages'),
    # 멀티모달 챗봇 메시지 (첨부파일 분석, SSE 스트리밍)
    path('messages/multimodal', MultimodalChatView.as_view(), name='chat-messages-multimodal'),
    # 기사별 챗봇 메시지 (SSE 스트리밍, RAG)
    path(
        'articles/<int:article_id>/messages',
        ArticleChatView.as_view(),
        name='chat-article-messages',
    ),
    # 채팅 세션 목록
    path('sessions', ChatSessionListView.as_view(), name='chat-sessions'),
    # 채팅 세션 상세 (메시지 히스토리)
    path(
        'sessions/<int:session_id>',
        ChatSessionDetailView.as_view(),
        name='chat-session-detail',
    ),
    # 채팅 세션 삭제 (Soft Delete)
    path(
        'sessions/<int:session_id>/delete',
        ChatSessionDeleteView.as_view(),
        name='chat-session-delete',
    ),
]
