import json
import logging
import re

from django.http import StreamingHttpResponse
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import status
from rest_framework.negotiation import BaseContentNegotiation
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from chat.serializers import (
    ChatMessageRequestSerializer,
    ChatSessionDetailSerializer,
    ChatSessionListSerializer,
    MultimodalChatRequestSerializer,
)
from chat.services.article_ranker import ArticleRanker
from chat.services.hybrid_search import HybridSearchService
from chat.services.intent_classifier import IntentClassifier, IntentType
from chat.services.openai_service import LLMService
from chat.services.rag_prompt_builder import RAGPromptBuilder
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


def _safe_int(value, default: int) -> int:
    """안전한 정수 변환"""
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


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


# DB에서 로드할 최대 메시지 수 (성능 보호)
MAX_HISTORY_MESSAGES = 100
DEFAULT_REFERENCE_ARTICLES = 5
MAX_REFERENCE_ARTICLES = 10

_ARTICLE_LIMIT_PATTERNS = (
    re.compile(r"(?P<count>\d{1,2})\s*(?:개|건)\s*(?:만|만요)?"),
    re.compile(r"(?P<count>\d{1,2})\s*개(?:의)?\s*(?:링크|기사|이슈|뉴스|항목)"),
    re.compile(r"top\s*(?P<count>\d{1,2})", re.IGNORECASE),
)


def _extract_requested_article_limit(
    message: str, default: int = DEFAULT_REFERENCE_ARTICLES,
) -> int:
    """질문에서 요청한 기사/링크 개수를 추출해 반환한다."""
    if not message:
        return default

    candidates = []
    for pattern in _ARTICLE_LIMIT_PATTERNS:
        for match in pattern.finditer(message):
            count = _safe_int(match.group("count"), 0)
            if count > 0:
                candidates.append(count)

    if not candidates:
        return default

    requested = candidates[-1]
    return max(1, min(requested, MAX_REFERENCE_ARTICLES))


def _load_chat_history(session, exclude_system: bool = True) -> list:
    """세션의 이전 대화 이력을 LLM messages 형태로 로드한다.

    오토 컴팩트 전략:
    - 메시지 수 <= COMPACT_THRESHOLD(20): 전체 이력 반환
    - 메시지 수 > COMPACT_THRESHOLD: context_summary + 최근 RECENT_MESSAGES_KEEP(10)개 반환

    성능 최적화:
    - 메시지가 MAX_HISTORY_MESSAGES(100)를 초과해도 최근 100개만 DB에서 로드
    - 500개 메시지 세션에서도 응답 시간 일정 유지

    Returns:
        [{"role": "user"|"assistant"|"system", "content": "..."}, ...]
    """
    ChatMessage = _get_message_model()
    qs = ChatMessage.objects.filter(session=session).order_by("created_at")
    if exclude_system:
        qs = qs.exclude(role="system")

    total_count = qs.count()

    # 임계값 이하면 전체 이력 반환
    if total_count <= LLMService.COMPACT_THRESHOLD:
        return [
            {"role": msg.role, "content": msg.content}
            for msg in qs
        ]

    # 임계값 초과: 최근 메시지만 DB에서 로드 (메모리 최적화)
    recent_keep = LLMService.RECENT_MESSAGES_KEEP
    load_limit = min(total_count, MAX_HISTORY_MESSAGES)

    # 역순으로 load_limit개만 가져온 뒤 다시 시간순 정렬
    # qs를 재활용하되 정렬만 역순으로 변경
    loaded_messages = list(qs.order_by("-created_at")[:load_limit])
    loaded_messages.reverse()  # 시간순 정렬

    old_messages = loaded_messages[:-recent_keep] if len(loaded_messages) > recent_keep else []
    recent_messages = loaded_messages[-recent_keep:]

    # 오래된 메시지가 있으면 요약 갱신
    if old_messages:
        _compact_session(session, old_messages)

    history = []
    # 요약을 시스템 메시지로 주입
    if session.context_summary:
        history.append({
            "role": "system",
            "content": f"[이전 대화 요약]\n{session.context_summary}",
        })

    # 최근 메시지 추가
    history.extend(
        {"role": msg.role, "content": msg.content}
        for msg in recent_messages
    )

    return history


def _save_partial_response(session, partial_content: str, refs: list):
    """SSE 연결 끊김 시 부분 응답을 DB에 저장한다."""
    try:
        ChatMessage = _get_message_model()
        ChatMessage.objects.create(
            session=session,
            role="assistant",
            content=partial_content + "\n\n[미완성 — 연결 끊김]",
            referenced_articles=[{"title": r.get("title", ""), "url": r.get("url", "")} for r in refs] if refs else [],
            tokens_used=LLMService.count_tokens(partial_content),
        )
        logger.info("부분 응답 저장 완료 (세션=%d, %d자)", session.id, len(partial_content))
    except Exception:
        logger.warning("부분 응답 저장 실패", exc_info=True)


def _complete_stream_in_background(llm_gen, session, accumulated: str, refs: list, msg_text: str = ""):
    """클라이언트 연결 끊김 후 LLM 스트림을 백그라운드 스레드에서 완료한다.

    SSE 제너레이터에서 GeneratorExit가 발생했지만 LLM 제너레이터가 아직
    토큰을 생성 중일 때, 별도 스레드에서 남은 토큰을 모두 소비하여
    완전한 응답을 DB에 저장한다.

    Args:
        llm_gen: 아직 소진되지 않은 LLM 스트림 제너레이터
        session: ChatSession 인스턴스
        accumulated: 연결 끊기기 전까지 누적된 텍스트
        refs: 참조 기사 목록
        msg_text: 원본 사용자 메시지 (토큰 카운팅용)
    """
    import threading

    def _finish():
        # accumulated + 남은 토큰을 하나의 변수에 누적하여 fallback 시에도 유실 방지
        full_content = accumulated
        try:
            from django.db import connection
            # 백그라운드 스레드는 이전 연결을 닫아 새 연결을 확보한다
            connection.close()

            for token in llm_gen:
                full_content += token

            ChatMessage = _get_message_model()
            ChatMessage.objects.create(
                session=session,
                role="assistant",
                content=full_content,
                referenced_articles=refs,
                tokens_used=LLMService.count_tokens(msg_text) + LLMService.count_tokens(full_content),
            )
            logger.info("백그라운드 스트림 완료 (세션=%d, %d자)", session.id, len(full_content))
        except Exception:
            logger.warning("백그라운드 스트림 완료 실패 — 부분 응답 저장", exc_info=True)
            if full_content:
                _save_partial_response(session, full_content, refs)
        finally:
            from django.db import connection
            connection.close()

    thread = threading.Thread(target=_finish, daemon=True, name=f"chat-bg-{session.id}")
    thread.start()


def _compact_session(session, old_messages):
    """오래된 메시지를 LLM으로 요약하여 session.context_summary에 저장한다."""
    service = LLMService()
    messages_for_summary = [
        {"role": msg.role, "content": msg.content}
        for msg in old_messages
    ]

    # 기존 요약이 있으면 포함하여 누적 요약
    if session.context_summary:
        messages_for_summary.insert(0, {
            "role": "system",
            "content": f"[기존 요약] {session.context_summary}",
        })

    summary = service.summarize_messages(messages_for_summary)
    if summary:
        session.context_summary = summary
        session.save(update_fields=["context_summary"])

        # 요약 완료된 메시지를 DB에서 삭제 (중복 요약 방지)
        ChatMessage = _get_message_model()
        ChatMessage.objects.filter(id__in=[m.id for m in old_messages]).delete()

        logger.info("세션 %d: 대화 요약 갱신 및 %d개 메시지 삭제 완료", session.id, len(old_messages))


@extend_schema_view(
    post=extend_schema(
        tags=["chat"],
        summary="글로벌 채팅 (RAG 파이프라인)",
        description='뉴스 기반 AI 챗봇. 의도 분류→하이브리드 검색→랭킹→RAG 프롬프트→스트리밍 5단계 파이프라인. SSE 스트리밍 응답.',
    )
)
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
            # GeneratorExit 핸들링을 위해 상위 스코프에서 초기화
            full = ""
            session = None
            refs = []
            llm_gen = None  # 백그라운드 완료 판별용 — None이면 LLM 스트림 미시작 또는 정상 완료
            # 즉시 ack 이벤트 전송 — 프론트에서 "생성 중..." 애니메이션 즉시 표시
            yield _sse_event("ack", {"status": "processing"})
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

                # 이전 대화 이력 로드 (현재 메시지 저장 전)
                chat_history = _load_chat_history(session)

                ChatMessage.objects.create(session=session, role="user", content=message)

                # ============ RAG 파이프라인 ============
                requested_article_limit = _extract_requested_article_limit(message)

                # 1단계: 의도 분류
                yield _sse_event("status", {"step": "intent_analysis"})
                classifier = IntentClassifier()
                intent = classifier.classify(message, chat_history=chat_history)

                # 2단계: 뉴스 검색 (NEWS_SEARCH일 때만)
                # FOLLOW_UP은 검색하지 않음 — chat_history에 이전 응답이 포함되어 있으므로
                # LLM이 이전 대화 맥락만으로 후속 질문에 답변할 수 있다.
                ranked_articles = []
                if intent.intent == IntentType.NEWS_SEARCH:
                    # 키워드/카테고리/시간 필터 모두 없으면 최신 1주일 기사 반환
                    search_time_range = intent.time_range
                    if not intent.keywords and not intent.category and not search_time_range:
                        search_time_range = "week"

                    yield _sse_event("status", {
                        "step": "searching",
                        "keywords": intent.keywords,
                        "category": intent.category,
                    })
                    search_service = HybridSearchService()
                    search_results = search_service.search(
                        keywords=intent.keywords,
                        category=intent.category,
                        time_range=search_time_range,
                        limit=20,
                        pg_fallback=True,
                    )
                    search_meta = search_service.get_last_search_meta()
                    fallback_notice = ""
                    if search_meta.get("used_vector_fallback"):
                        fallback_notice = str(search_meta.get("notice_message") or "")

                    # 검색 결과 없으면 시간 범위를 점진적으로 완화하여 재검색
                    # today → 3days → week → month → (카테고리 제거) → 전체
                    if not search_results and (intent.keywords or intent.category or search_time_range):
                        current_range = search_time_range
                        current_category = intent.category

                        while not search_results:
                            next_range = HybridSearchService.get_next_time_range(current_range)

                            if next_range is not None:
                                # 시간 범위 한 단계 완화
                                current_range = next_range
                            elif current_category is not None:
                                # 시간 범위 소진 → 카테고리 필터 제거 + month로 재시도
                                current_category = None
                                current_range = "month"
                            else:
                                # 모든 필터 소진 — 루프 종료
                                break

                            logger.info(
                                "검색 결과 없음 — 필터 완화 재검색 (keywords=%s, time_range=%s, category=%s)",
                                intent.keywords, current_range, current_category,
                            )
                            search_results = search_service.search(
                                keywords=intent.keywords,
                                category=current_category,
                                time_range=current_range,
                                limit=20,
                                pg_fallback=True,
                            )

                    if search_results:
                        status_payload = {
                            "step": "articles_found",
                            "count": len(search_results),
                        }
                        if fallback_notice:
                            status_payload["notice"] = fallback_notice
                        yield _sse_event("status", status_payload)

                        # 3단계: 기사 랭킹
                        ranker = ArticleRanker()
                        user_pref_dict = _get_user_preference_dict(request.user.id)
                        ranked_articles = ranker.rank(
                            search_results,
                            top_n=requested_article_limit,
                            user_preferences=user_pref_dict,
                        )

                        # reference 이벤트 전송 (내부 링크 사용, ID 없으면 원본 URL)
                        for item in ranked_articles:
                            article_id = item.article.id
                            ref_url = f"/news/{article_id}" if article_id else item.article.url
                            yield _sse_event("reference", {
                                "title": item.article.title,
                                "url": ref_url,
                                "article_id": _safe_int(article_id, None),
                                "category": item.article.category,
                                "source": item.article.source,
                                "rank": item.rank,
                            })
                    else:
                        # 검색 결과 없음 → 프론트에 no_results 알림
                        yield _sse_event("status", {
                            "step": "no_results",
                            "keywords": intent.keywords,
                        })

                # 4단계: RAG 프롬프트 빌드 (맞춤 지시사항 포함)
                builder = RAGPromptBuilder()
                service = LLMService()
                pref_str = service.get_user_preferences(request.user.id)
                user_custom = getattr(request.user, 'custom_instructions', '') or ''
                # 응답 언어 설정을 지시사항에 반영
                resp_lang = getattr(request.user, 'response_language', 'ko') or 'ko'
                lang_instruction = ""
                if resp_lang == 'en':
                    lang_instruction = "반드시 영어로 답변하라."
                elif resp_lang == 'auto':
                    lang_instruction = "사용자의 질문 언어와 동일한 언어로 답변하라."
                combined_instructions = "\n".join(
                    part for part in [user_custom.strip(), lang_instruction] if part
                )
                system_prompt = builder.build(
                    ranked_articles,
                    message,
                    intent,
                    user_preferences=pref_str,
                    context_summary=session.context_summary or "",
                    custom_instructions=combined_instructions,
                )

                # 5단계: LLM 스트리밍 응답 생성
                yield _sse_event("status", {"step": "generating"})
                refs = [
                    {
                        "title": item.article.title,
                        "url": f"/news/{item.article.id}" if item.article.id else item.article.url,
                    }
                    for item in ranked_articles
                ]
                llm_gen = service.generate_stream(
                    question=message,
                    system_prompt_override=system_prompt,
                    user_context=user_context,
                    chat_history=chat_history,
                )
                for token in llm_gen:
                    full += token
                    yield _sse_event("token", {"token": token})
                llm_gen = None  # 정상 완료 — 제너레이터 소진됨

                # 토큰 카운팅: 입력(메시지) + 출력(응답) 합산
                tokens_used = LLMService.count_tokens(message) + LLMService.count_tokens(full)
                msg_len = len(full)
                ChatMessage.objects.create(
                    session=session,
                    role="assistant",
                    content=full,
                    referenced_articles=refs,
                    tokens_used=tokens_used,
                )
                full = ""  # DB 저장 완료 — done yield에서 GeneratorExit 시 이중 저장 방지
                yield _sse_event("done", {
                    "session_id": session.id,
                    "message_length": msg_len,
                    "tokens_used": tokens_used,
                    "intent": intent.intent.value,
                    "articles_count": len(ranked_articles),
                })
            except GeneratorExit:
                # 클라이언트 연결 끊김
                if session and llm_gen is not None:
                    # LLM 제너레이터가 아직 살아있으면 백그라운드에서 완료
                    _complete_stream_in_background(llm_gen, session, full, refs, message)
                elif full and session:
                    # LLM 스트림 전에 끊긴 경우 (검색/랭킹 단계) — 부분 저장
                    _save_partial_response(session, full, refs)
                logger.info("글로벌 채팅 SSE 연결 끊김 (세션=%s)", getattr(session, 'id', '?'))
                return
            except Exception:
                logger.exception("global chat stream failed")
                # 예외 발생 시에도 부분 응답 저장 시도
                if full and session:
                    _save_partial_response(session, full, refs)
                yield _sse_event(
                    "error",
                    {"code": "CHAT_STREAM_ERROR", "message": "AI 응답 생성 중 오류가 발생했습니다."},
                )
                return

        response = StreamingHttpResponse(event_stream(), content_type="text/event-stream")
        response["Cache-Control"] = "no-cache"
        response["X-Accel-Buffering"] = "no"
        return response


@extend_schema_view(
    post=extend_schema(
        tags=["chat"],
        summary="기사 기반 채팅",
        description='특정 기사 컨텍스트를 포함한 AI 대화. SSE 스트리밍 응답.',
    )
)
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
            # GeneratorExit 핸들링을 위해 상위 스코프에서 초기화
            full = ""
            session = None
            llm_gen = None  # 백그라운드 완료 판별용
            # 즉시 ack 이벤트 전송 — 프론트에서 "생성 중..." 애니메이션 즉시 표시
            yield _sse_event("ack", {"status": "processing"})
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

                # 이전 대화 이력 로드 (현재 메시지 저장 전)
                chat_history = _load_chat_history(session)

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
                # 맞춤 지시사항 + 응답 언어를 user_context로 주입
                article_user_context = _build_article_chat_user_context(request.user)
                article_refs = [{"title": article.title, "url": getattr(article, "url", "")}]
                llm_gen = service.generate_stream(
                    question=message, context_type="article_specific", article_context=context,
                    user_context=article_user_context,
                    chat_history=chat_history,
                )
                for token in llm_gen:
                    full += token
                    yield _sse_event("token", {"token": token})
                llm_gen = None  # 정상 완료 — 제너레이터 소진됨

                # 토큰 카운팅: 입력(메시지) + 출력(응답) 합산
                tokens_used = LLMService.count_tokens(message) + LLMService.count_tokens(full)
                msg_len = len(full)
                ChatMessage.objects.create(
                    session=session,
                    role="assistant",
                    content=full,
                    referenced_articles=article_refs,
                    tokens_used=tokens_used,
                )
                full = ""  # DB 저장 완료 — done yield에서 GeneratorExit 시 이중 저장 방지
                yield _sse_event("done", {"session_id": session.id, "article_id": article.id, "message_length": msg_len, "tokens_used": tokens_used})
            except GeneratorExit:
                # 클라이언트 연결 끊김
                article_refs = [{"title": article.title, "url": getattr(article, "url", "")}]
                if session and llm_gen is not None:
                    # LLM 제너레이터가 아직 살아있으면 백그라운드에서 완료
                    _complete_stream_in_background(llm_gen, session, full, article_refs, message)
                elif full and session:
                    # LLM 스트림 전에 끊긴 경우 — 부분 저장
                    _save_partial_response(session, full, article_refs)
                logger.info("기사 채팅 SSE 연결 끊김 (세션=%s)", getattr(session, 'id', '?'))
                return
            except Exception:
                logger.exception("article chat stream failed")
                # 예외 발생 시에도 부분 응답 저장 시도
                if full and session:
                    article_refs = [{"title": article.title, "url": getattr(article, "url", "")}]
                    _save_partial_response(session, full, article_refs)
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

        # N+1 방지: message_count를 annotate로 주입
        from django.db.models import Count
        qs = qs.annotate(_message_count=Count("messages")).order_by("-updated_at")

        # 페이지네이션
        page = max(1, _safe_int(request.query_params.get("page"), 1))
        page_size = max(1, min(_safe_int(request.query_params.get("page_size"), 20), 50))
        total_count = qs.count()
        total_pages = (total_count + page_size - 1) // page_size if total_count else 0
        offset = (page - 1) * page_size
        sessions = qs[offset:offset + page_size]

        data = ChatSessionListSerializer(sessions, many=True).data
        return success_response(
            data=data,
            request=request,
            meta={
                "pagination": {
                    "type": "offset",
                    "current_page": page,
                    "per_page": page_size,
                    "total_pages": total_pages,
                    "total_count": total_count,
                }
            },
        )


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


def _coerce_to_list(value) -> list:
    """다양한 타입을 안전하게 리스트로 변환한다.

    dict → keys 리스트, list/tuple → list, None/기타 → 빈 리스트.
    """
    if isinstance(value, dict):
        return list(value.keys())
    if isinstance(value, (list, tuple)):
        return list(value)
    return []


def _build_article_chat_user_context(user) -> str:
    """기사 채팅용 사용자 맞춤 지시사항 컨텍스트를 빌드한다."""
    parts = []
    custom = getattr(user, 'custom_instructions', '') or ''
    if custom.strip():
        parts.append(
            f"[사용자 맞춤 지시사항]\n{custom.strip()}"
        )
    resp_lang = getattr(user, 'response_language', 'ko') or 'ko'
    if resp_lang == 'en':
        parts.append("반드시 영어로 답변하라.")
    elif resp_lang == 'auto':
        parts.append("사용자의 질문 언어와 동일한 언어로 답변하라.")
    return "\n".join(parts)


def _get_user_preference_dict(user_id: int) -> dict:
    """사용자 선호 카테고리/키워드를 ArticleRanker용 dict로 반환한다.

    get_my_favorite_category/key_word는 {이름: 횟수} dict를 반환하므로
    ArticleRanker가 기대하는 리스트 형태로 변환한다.

    Returns:
        {"categories": ["경제", ...], "keywords": ["삼성", ...]}
    """
    try:
        from django.apps import apps

        Article = apps.get_model("articles", "Article")
        categories = Article.get_my_favorite_category(user_id)
        keywords = Article.get_my_favorite_key_word(user_id)

        return {
            "categories": _coerce_to_list(categories),
            "keywords": _coerce_to_list(keywords),
        }
    except Exception:
        logger.debug("사용자 선호 정보 로드 실패", exc_info=True)
        return {"categories": [], "keywords": []}


def _generate_thumbnail_base64(uploaded_file) -> str:
    """이미지 파일의 100x100 JPEG 썸네일을 base64로 반환한다."""
    import base64
    import io

    try:
        from PIL import Image

        img = Image.open(uploaded_file)
        img.thumbnail((100, 100))
        if img.mode in ("RGBA", "P"):
            img = img.convert("RGB")
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=60)
        uploaded_file.seek(0)
        return base64.b64encode(buf.getvalue()).decode("ascii")
    except Exception:
        logger.debug("썸네일 생성 실패", exc_info=True)
        uploaded_file.seek(0)
        return ""


@extend_schema_view(
    post=extend_schema(
        tags=["chat"],
        summary="멀티모달 채팅 (첨부파일 분석)",
        description='이미지/PDF/텍스트 첨부파일을 Gemini 멀티모달로 분석. SSE 스트리밍 응답. multipart/form-data.',
    )
)
class MultimodalChatView(APIView):
    """첨부파일 포함 멀티모달 채팅 SSE 엔드포인트"""

    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]
    throttle_scope = "chat_message"
    content_negotiation_class = IgnoreClientContentNegotiation

    def post(self, request):
        serializer = MultimodalChatRequestSerializer(
            data=request.data, context={"request": request}
        )
        if not serializer.is_valid():
            return error_response(
                code="VALIDATION_ERROR",
                message="입력값이 유효하지 않습니다.",
                details=_format_errors(serializer.errors),
                status_code=status.HTTP_400_BAD_REQUEST,
                request=request,
            )

        message = serializer.validated_data.get("message", "")
        session_id = serializer.validated_data.get("session_id")
        files = request.FILES.getlist("files")

        def event_stream():
            full = ""
            session = None
            llm_gen = None  # 백그라운드 완료 판별용

            yield _sse_event("ack", {"status": "processing"})

            try:
                ChatSession = _get_session_model()
                ChatMessage = _get_message_model()

                # 세션 생성 또는 조회
                if session_id:
                    try:
                        session = ChatSession.objects.get(
                            id=session_id, user=request.user, deleted_at__isnull=True
                        )
                    except ChatSession.DoesNotExist:
                        yield _sse_event("error", {
                            "code": "CHAT_SESSION_NOT_FOUND",
                            "message": "세션이 없습니다.",
                        })
                        return
                else:
                    title = message[:50] if message.strip() else "파일 분석"
                    session = ChatSession.objects.create(
                        user=request.user, title=title, is_active=True,
                    )
                    yield _sse_event("session_created", {
                        "session_id": session.id, "title": session.title,
                    })

                # 첨부파일 메타데이터 생성 + 썸네일
                attachments_meta = []
                for f in files:
                    meta = {
                        "name": f.name,
                        "mime_type": f.content_type,
                        "size": f.size,
                    }
                    if f.content_type and f.content_type.startswith("image/"):
                        thumb = _generate_thumbnail_base64(f)
                        if thumb:
                            meta["thumbnail_base64"] = thumb
                    attachments_meta.append(meta)

                # attachments 이벤트 전송
                yield _sse_event("attachments", {"files": attachments_meta})

                # 이전 대화 이력 로드
                chat_history = _load_chat_history(session)

                # 사용자 메시지 저장 (첨부파일 메타 포함)
                ChatMessage.objects.create(
                    session=session,
                    role="user",
                    content=message or "(첨부파일 분석 요청)",
                    attachments=attachments_meta,
                )

                # 멀티모달 LLM 스트리밍
                yield _sse_event("status", {"step": "generating"})
                service = LLMService()

                llm_gen = service.generate_multimodal_stream(
                    question=message,
                    files=files,
                    chat_history=chat_history,
                )
                for token in llm_gen:
                    full += token
                    yield _sse_event("token", {"token": token})
                llm_gen = None  # 정상 완료 — 제너레이터 소진됨

                # AI 응답 저장
                tokens_used = LLMService.count_tokens(message) + LLMService.count_tokens(full)
                msg_len = len(full)
                ChatMessage.objects.create(
                    session=session,
                    role="assistant",
                    content=full,
                    tokens_used=tokens_used,
                )
                full = ""  # DB 저장 완료 — done yield에서 GeneratorExit 시 이중 저장 방지

                yield _sse_event("done", {
                    "session_id": session.id,
                    "message_length": msg_len,
                    "tokens_used": tokens_used,
                    "attachments_count": len(files),
                })

            except GeneratorExit:
                if session and llm_gen is not None:
                    # LLM 제너레이터가 아직 살아있으면 백그라운드에서 완료
                    _complete_stream_in_background(llm_gen, session, full, [], message)
                elif full and session:
                    # LLM 스트림 전에 끊긴 경우 — 부분 저장
                    _save_partial_response(session, full, [])
                logger.info(
                    "멀티모달 채팅 SSE 연결 끊김 (세션=%s)",
                    getattr(session, "id", "?"),
                )
                return
            except Exception:
                logger.exception("multimodal chat stream failed")
                if full and session:
                    _save_partial_response(session, full, [])
                yield _sse_event("error", {
                    "code": "CHAT_STREAM_ERROR",
                    "message": "AI 응답 생성 중 오류가 발생했습니다.",
                })
                return

        response = StreamingHttpResponse(event_stream(), content_type="text/event-stream")
        response["Cache-Control"] = "no-cache"
        response["X-Accel-Buffering"] = "no"
        return response


def _format_errors(errors):
    rows = []
    for field, messages in errors.items():
        if isinstance(messages, list):
            for msg in messages:
                rows.append({"field": field, "code": "VALIDATION_ERROR", "message": str(msg)})
        else:
            rows.append({"field": field, "code": "VALIDATION_ERROR", "message": str(messages)})
    return rows
