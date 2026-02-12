import enum
import logging
import threading
import time
from typing import Generator, Optional

from django.conf import settings

logger = logging.getLogger("chat")

FALLBACK_RESPONSE = "현재 AI 응답이 지연되고 있습니다. 잠시 후 다시 시도해 주세요."


class CircuitState(enum.Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


class LLMService:
    """Gemini 기반 LLM 서비스 (Circuit Breaker + Fallback)."""

    _state = CircuitState.CLOSED
    _failure_count = 0
    _last_failure_time = 0.0
    _failure_threshold = 5
    _recovery_timeout = 60
    _lock = threading.Lock()

    COMPACT_THRESHOLD = 20
    RECENT_MESSAGES_KEEP = 10

    def __init__(self):
        self.timeout = float(getattr(settings, "LLM_TIMEOUT_SECONDS", 20))
        self.api_key = getattr(settings, "GEMINI_API_KEY", "")
        self.model = getattr(settings, "GEMINI_MODEL", "gemini-2.5-flash")

    def generate_stream(
        self,
        question: str,
        context_type: str = "global",
        article_context: Optional[dict] = None,
        related_articles: Optional[list] = None,
        user_preferences: str = "",
        user_context: str = "",
        chat_history: Optional[list] = None,
        system_prompt_override: Optional[str] = None,
    ) -> Generator[str, None, None]:
        """LLM 스트리밍 응답을 생성한다.

        Args:
            question: 사용자 질문
            context_type: 컨텍스트 유형 ("global" 또는 "article_specific")
            article_context: 기사 컨텍스트 (article_specific 시)
            related_articles: 관련 기사 목록
            user_preferences: 사용자 선호 정보
            user_context: 사용자 컨텍스트
            chat_history: 이전 대화 이력 [{"role": "user"|"assistant", "content": "..."}]
            system_prompt_override: RAG 파이프라인에서 빌드한 시스템 프롬프트 (지정 시 _build_prompt 무시)
        """
        if self._is_circuit_open() or not self.api_key:
            yield self.get_fallback_response()
            return

        if system_prompt_override:
            system_prompt = system_prompt_override
        else:
            system_prompt = self._build_prompt(
                context_type=context_type,
                article_context=article_context,
                related_articles=related_articles,
                user_preferences=user_preferences,
                user_context=user_context,
                question=question,
            )
        try:
            yield from self._stream_gemini(system_prompt, question, chat_history=chat_history)
            self._on_success()
        except Exception:
            self._on_failure()
            logger.warning("LLM stream call failed", exc_info=True)
            yield self.get_fallback_response()

    def _stream_gemini(
        self,
        system_prompt: str,
        question: str,
        chat_history: Optional[list] = None,
    ) -> Generator[str, None, None]:
        import google.generativeai as genai

        genai.configure(api_key=self.api_key)

        gemini_history = []
        effective_system_prompt = system_prompt
        if chat_history:
            for msg in chat_history:
                if msg["role"] == "system":
                    effective_system_prompt += f"\n\n{msg['content']}"
                else:
                    role = "model" if msg["role"] == "assistant" else "user"
                    gemini_history.append({"role": role, "parts": [msg["content"]]})

        model = genai.GenerativeModel(
            model_name=self.model,
            system_instruction=effective_system_prompt,
        )

        if gemini_history:
            chat = model.start_chat(history=gemini_history)
            response = chat.send_message(question, stream=True)
        else:
            response = model.generate_content(question, stream=True)

        for chunk in response:
            try:
                if chunk.text:
                    yield chunk.text
            except ValueError:
                logger.warning("Gemini safety filter blocked response chunk")
                continue

    # ============================================================
    # 멀티모달 스트리밍 (이미지/PDF/텍스트 첨부파일 분석)
    # ============================================================

    def generate_multimodal_stream(
        self,
        question: str,
        files: list,
        chat_history: Optional[list] = None,
        system_prompt: Optional[str] = None,
    ) -> Generator[str, None, None]:
        """첨부파일 포함 멀티모달 스트리밍 응답을 생성한다.

        Args:
            question: 사용자 질문 (빈 문자열 가능 — 파일만 전송 시)
            files: Django UploadedFile 리스트
            chat_history: 이전 대화 이력
            system_prompt: 시스템 프롬프트 (기본값: 첨부파일 분석 전용)
        """
        if self._is_circuit_open() or not self.api_key:
            yield self.get_fallback_response()
            return

        if not system_prompt:
            system_prompt = (
                "너는 뉴스 인텔리전스 AI 어시스턴트다. "
                "사용자가 첨부한 파일(이미지, PDF, 텍스트)을 분석하고 한국어로 답변하라. "
                "이미지의 경우 내용을 자세히 설명하고, PDF와 텍스트는 핵심을 요약하라. "
                "사용자의 질문이 있으면 파일 내용을 근거로 답변하라."
            )

        try:
            yield from self._stream_gemini_multimodal(
                system_prompt, question, files, chat_history=chat_history,
            )
            self._on_success()
        except Exception:
            self._on_failure()
            logger.warning("LLM multimodal stream failed", exc_info=True)
            yield self.get_fallback_response()

    def _stream_gemini_multimodal(
        self,
        system_prompt: str,
        question: str,
        files: list,
        chat_history: Optional[list] = None,
    ) -> Generator[str, None, None]:
        """Gemini 멀티모달 API를 직접 호출하여 스트리밍한다."""
        import google.generativeai as genai

        genai.configure(api_key=self.api_key)

        # 대화 이력에서 시스템 메시지 통합
        gemini_history = []
        effective_system_prompt = system_prompt
        if chat_history:
            for msg in chat_history:
                if msg["role"] == "system":
                    effective_system_prompt += f"\n\n{msg['content']}"
                else:
                    role = "model" if msg["role"] == "assistant" else "user"
                    gemini_history.append({"role": role, "parts": [msg["content"]]})

        model = genai.GenerativeModel(
            model_name=self.model,
            system_instruction=effective_system_prompt,
        )

        # 멀티모달 파트 구성
        parts = []
        uploaded_files = []  # 스트리밍 완료 후 정리할 업로드 파일 목록
        for f in files:
            mime = getattr(f, "content_type", "application/octet-stream")
            file_data = f.read()
            f.seek(0)  # 썸네일 생성 등 후속 사용을 위해 되감기

            if mime.startswith("image/"):
                # 이미지: 인라인 바이너리
                parts.append({"mime_type": mime, "data": file_data})
            elif mime == "application/pdf":
                # PDF: 임시파일 경유 업로드
                import tempfile
                with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
                    tmp.write(file_data)
                    tmp_path = tmp.name
                try:
                    uploaded = genai.upload_file(tmp_path, mime_type=mime)
                    parts.append(uploaded)
                    uploaded_files.append(uploaded)
                finally:
                    import os
                    os.unlink(tmp_path)
            else:
                # 텍스트 계열: UTF-8 디코딩 후 문자열
                try:
                    text_content = file_data.decode("utf-8")
                except UnicodeDecodeError:
                    text_content = file_data.decode("utf-8", errors="replace")
                except AttributeError:
                    # bytes가 아닌 경우 (이미 문자열 등) 안전 변환
                    text_content = str(file_data)
                file_name = getattr(f, "name", "file")
                parts.append(f"[첨부파일: {file_name}]\n{text_content}")

        # 사용자 질문 추가
        if question:
            parts.append(question)

        # 대화 이력이 있으면 chat 모드, 없으면 단일 요청
        try:
            if gemini_history:
                chat = model.start_chat(history=gemini_history)
                response = chat.send_message(parts, stream=True)
            else:
                response = model.generate_content(parts, stream=True)

            for chunk in response:
                try:
                    if chunk.text:
                        yield chunk.text
                except ValueError:
                    logger.warning("Gemini safety filter blocked multimodal response chunk")
                    continue
        finally:
            # 업로드한 PDF 파일을 Google 서버에서 삭제 (프라이버시 + 할당량 관리)
            for uf in uploaded_files:
                try:
                    genai.delete_file(uf.name)
                except Exception:
                    logger.debug("업로드 파일 삭제 실패: %s", getattr(uf, "name", "?"))

    def summarize_messages(self, messages: list) -> str:
        if not messages or not self.api_key:
            return ""

        conversation_text = "\n".join(
            f"{'사용자' if m['role'] == 'user' else 'AI'}: {m['content'][:500]}"
            for m in messages
        )

        summary_prompt = (
            "다음 대화를 3~5문장으로 간결하게 요약하라. "
            "사용자의 관심사, 질문 패턴, 중요한 정보를 보존하라.\n\n"
            f"{conversation_text}"
        )

        try:
            return self._summarize_gemini(summary_prompt)
        except Exception:
            logger.warning("Conversation summary generation failed", exc_info=True)
            return ""

    def _summarize_gemini(self, prompt: str) -> str:
        import google.generativeai as genai

        genai.configure(api_key=self.api_key)
        model = genai.GenerativeModel(
            model_name=self.model,
            system_instruction="대화 내용을 간결하게 요약하는 어시스턴트다.",
        )
        response = model.generate_content(prompt)
        try:
            return response.text.strip() if response.text else ""
        except ValueError:
            return ""

    def get_fallback_response(self) -> str:
        return FALLBACK_RESPONSE

    @staticmethod
    def count_tokens(text: str, model: str = "gpt-4o-mini") -> int:
        try:
            import tiktoken

            try:
                encoding = tiktoken.encoding_for_model(model)
            except KeyError:
                encoding = tiktoken.get_encoding("cl100k_base")
            return len(encoding.encode(text))
        except ImportError:
            logger.debug("tiktoken is not installed; token counting skipped")
            return 0
        except Exception:
            logger.debug("Token count failed", exc_info=True)
            return 0

    def search_related_articles(self, question: str, limit: int = 3) -> list:
        from articles.services.search_service import SearchService

        rows, _ = SearchService().search(query=question, page=1, limit=limit)
        return rows[:limit]

    def get_user_preferences(self, user_id: int) -> str:
        from django.apps import apps

        Article = apps.get_model("articles", "Article")
        categories = Article.get_my_favorite_category(user_id)
        keywords = Article.get_my_favorite_key_word(user_id)
        reads = sum(Article.get_number_of_written_articles(user_id).values())
        return f"선호 카테고리={categories}, 선호 키워드={keywords}, 최근 7일 읽음={reads}"

    def _build_prompt(
        self,
        context_type: str,
        article_context: Optional[dict],
        related_articles: Optional[list],
        user_preferences: str,
        user_context: str,
        question: str,
    ) -> str:
        if context_type == "article_specific" and article_context:
            return (
                "너는 뉴스 도우미다. 기사 내용을 근거로 간결하게 답하라.\n"
                f"기사 제목: {article_context.get('title','')}\n"
                f"기사 내용: {article_context.get('content','')[:4000]}\n"
                f"질문: {question}"
            )
        return (
            "너는 뉴스 도우미다. 사실 기반으로 답하고 모르면 모른다고 답하라.\n"
            f"사용자 선호: {user_preferences}\n"
            f"사용자 컨텍스트: {user_context}\n"
            f"참고 기사 수: {len(related_articles or [])}\n"
            f"질문: {question}"
        )

    @classmethod
    def _is_circuit_open(cls):
        with cls._lock:
            if cls._state == CircuitState.CLOSED:
                return False
            if cls._state == CircuitState.OPEN:
                if time.time() - cls._last_failure_time >= cls._recovery_timeout:
                    cls._state = CircuitState.HALF_OPEN
                    return False
                return True
            return False

    @classmethod
    def _on_success(cls):
        with cls._lock:
            cls._state = CircuitState.CLOSED
            cls._failure_count = 0

    @classmethod
    def _on_failure(cls):
        with cls._lock:
            cls._failure_count += 1
            cls._last_failure_time = time.time()
            if cls._failure_count >= cls._failure_threshold:
                cls._state = CircuitState.OPEN
            elif cls._state == CircuitState.HALF_OPEN:
                cls._state = CircuitState.OPEN


# 하위 호환 별칭
OpenAIService = LLMService
