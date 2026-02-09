import json
import logging

from django.http import StreamingHttpResponse
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import status
from rest_framework.negotiation import BaseContentNegotiation
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from chat.serializers import ChatMessageRequestSerializer, ChatSessionDetailSerializer, ChatSessionListSerializer
from chat.services.openai_service import LLMService
from common.exceptions import ArticleNotFoundException, ChatSessionNotFoundException
from common.response import error_response, success_response

logger = logging.getLogger("chat")


class IgnoreClientContentNegotiation(BaseContentNegotiation):
    """SSE 응답에서 Accept 헤더로 인한 406을 방지한다."""

    def select_parser(self, request, parsers):
        return parsers[0] if parsers else None

    def select_renderer(self, request, renderers, format_suffix=None):
        renderer = renderers[0]
        return renderer, renderer.media_type


def _get_session_model():
    from django.apps import apps

    return apps.get_model("chat", "ChatSession")


def _get_message_model():
    from django.apps import apps

    return apps.get_model("chat", "ChatMessage")


def _get_article_model():
    from django.apps import apps

    return apps.get_model("articles", "Article")


def _sse_event(event_type: str, data: dict) -> str:
    return f"event: {event_type}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@extend_schema_view(post=extend_schema(tags=["chat"], summary="글로벌 채팅"))
class ChatMessageView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "chat_message"
    content_negotiation_class = IgnoreClientContentNegotiation

    def post(self, request):
        serializer = ChatMessageRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response(
                code="VALIDATION_ERROR",
                message="입력값이 유효하지 않습니다.",
                details=_format_errors(serializer.errors),
                status_code=status.HTTP_400_BAD_REQUEST,
                request=request,
            )
        message = serializer.validated_data["message"]
        session_id = serializer.validated_data.get("session_id")
        user_context = serializer.validated_data.get("context", "")

        def event_stream():
            try:
                ChatSession = _get_session_model()
                ChatMessage = _get_message_model()
                if session_id:
                    try:
                        session = ChatSession.objects.get(
                            id=session_id, user=request.user, deleted_at__isnull=True
                        )
                    except ChatSession.DoesNotExist:
                        yield _sse_event("error", {"code": "CHAT_SESSION_NOT_FOUND", "message": "세션이 없습니다."})
                        return
                else:
                    session = ChatSession.objects.create(
                        user=request.user,
                        title=message[:50],
                        is_active=True,
                    )
                    yield _sse_event("session_created", {"session_id": session.id, "title": session.title})

                ChatMessage.objects.create(session=session, role="user", content=message)
                service = LLMService()
                refs = service.search_related_articles(message)
                for ref in refs:
                    yield _sse_event(
                        "reference",
                        {"title": ref.get("title", ""), "url": ref.get("url", ""), "category": ref.get("category", "")},
                    )
                pref = service.get_user_preferences(request.user.id)
                full = ""
                for token in service.generate_stream(
                    question=message,
                    context_type="global",
                    related_articles=refs,
                    user_preferences=pref,
                    user_context=user_context,
                ):
                    full += token
                    yield _sse_event("token", {"token": token})
                ChatMessage.objects.create(
                    session=session,
                    role="assistant",
                    content=full,
                    referenced_articles=[{"title": row.get("title"), "url": row.get("url")} for row in refs],
                )
                yield _sse_event("done", {"session_id": session.id, "message_length": len(full)})
            except Exception:
                logger.exception("global chat stream failed")
                yield _sse_event(
                    "error",
                    {"code": "CHAT_STREAM_ERROR", "message": "AI 응답 생성 중 오류가 발생했습니다."},
                )
                return

        response = StreamingHttpResponse(event_stream(), content_type="text/event-stream")
        response["Cache-Control"] = "no-cache"
        response["X-Accel-Buffering"] = "no"
        return response


@extend_schema_view(post=extend_schema(tags=["chat"], summary="기사 기반 채팅"))
class ArticleChatView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "chat_article"
    content_negotiation_class = IgnoreClientContentNegotiation

    def post(self, request, article_id):
        serializer = ChatMessageRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response(
                code="VALIDATION_ERROR",
                message="입력값이 유효하지 않습니다.",
                details=_format_errors(serializer.errors),
                status_code=status.HTTP_400_BAD_REQUEST,
                request=request,
            )
        message = serializer.validated_data["message"]
        session_id = serializer.validated_data.get("session_id")
        Article = _get_article_model()
        article_qs = Article.objects.filter(deleted_at__isnull=True) if hasattr(Article, "deleted_at") else Article.objects
        try:
            article = article_qs.get(id=article_id)
        except Article.DoesNotExist as exc:
            raise ArticleNotFoundException(article_id=article_id) from exc

        def event_stream():
            try:
                ChatSession = _get_session_model()
                ChatMessage = _get_message_model()
                if session_id:
                    try:
                        session = ChatSession.objects.get(
                            id=session_id, user=request.user, deleted_at__isnull=True
                        )
                    except ChatSession.DoesNotExist:
                        yield _sse_event("error", {"code": "CHAT_SESSION_NOT_FOUND", "message": "세션이 없습니다."})
                        return
                else:
                    session = ChatSession.objects.create(
                        user=request.user,
                        title=f"[기사] {article.title[:40]}",
                        is_active=True,
                    )
                    yield _sse_event("session_created", {"session_id": session.id, "title": session.title})

                ChatMessage.objects.create(session=session, role="user", content=message)
                yield _sse_event(
                    "reference",
                    {"title": article.title, "url": getattr(article, "url", ""), "category": article.category.code if article.category else ""},
                )
                service = LLMService()
                context = {
                    "title": article.title,
                    "content": article.content,
                    "write_date": article.write_date.isoformat() if article.write_date else "",
                }
                full = ""
                for token in service.generate_stream(
                    question=message, context_type="article_specific", article_context=context
                ):
                    full += token
                    yield _sse_event("token", {"token": token})
                ChatMessage.objects.create(
                    session=session,
                    role="assistant",
                    content=full,
                    referenced_articles=[{"title": article.title, "url": getattr(article, "url", "")}],
                )
                yield _sse_event("done", {"session_id": session.id, "article_id": article.id, "message_length": len(full)})
            except Exception:
                logger.exception("article chat stream failed")
                yield _sse_event(
                    "error",
                    {"code": "CHAT_STREAM_ERROR", "message": "AI 응답 생성 중 오류가 발생했습니다."},
                )
                return

        response = StreamingHttpResponse(event_stream(), content_type="text/event-stream")
        response["Cache-Control"] = "no-cache"
        response["X-Accel-Buffering"] = "no"
        return response


@extend_schema_view(get=extend_schema(tags=["chat"], summary="채팅 세션 목록"))
class ChatSessionListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        ChatSession = _get_session_model()
        qs = ChatSession.objects.filter(user=request.user, is_active=True)
        if hasattr(ChatSession, "deleted_at"):
            qs = qs.filter(deleted_at__isnull=True)
        data = ChatSessionListSerializer(qs.order_by("-updated_at"), many=True).data
        return success_response(data=data, request=request)


@extend_schema_view(get=extend_schema(tags=["chat"], summary="채팅 세션 상세"))
class ChatSessionDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, session_id):
        ChatSession = _get_session_model()
        try:
            session = ChatSession.objects.get(id=session_id, user=request.user, deleted_at__isnull=True)
        except ChatSession.DoesNotExist as exc:
            raise ChatSessionNotFoundException(session_id=session_id) from exc
        return success_response(data=ChatSessionDetailSerializer(session).data, request=request)


@extend_schema_view(delete=extend_schema(tags=["chat"], summary="채팅 세션 삭제"))
class ChatSessionDeleteView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request, session_id):
        ChatSession = _get_session_model()
        try:
            session = ChatSession.objects.get(id=session_id, user=request.user, deleted_at__isnull=True)
        except ChatSession.DoesNotExist as exc:
            raise ChatSessionNotFoundException(session_id=session_id) from exc
        if hasattr(session, "deleted_at"):
            from django.utils import timezone

            session.deleted_at = timezone.now()
        session.is_active = False
        session.save(update_fields=["is_active", "deleted_at"] if hasattr(session, "deleted_at") else ["is_active"])
        return success_response(data=None, message="채팅 세션이 삭제되었습니다.", request=request)


def _format_errors(errors):
    rows = []
    for field, messages in errors.items():
        if isinstance(messages, list):
            for msg in messages:
                rows.append({"field": field, "code": "VALIDATION_ERROR", "message": str(msg)})
        else:
            rows.append({"field": field, "code": "VALIDATION_ERROR", "message": str(messages)})
    return rows
