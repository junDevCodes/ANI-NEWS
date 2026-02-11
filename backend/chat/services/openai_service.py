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
    """LLM 호출 서비스 (OpenAI / Gemini, Circuit Breaker + Fallback).

    LLM_PROVIDER 설정에 따라 OpenAI 또는 Gemini API를 사용합니다.
    환경변수로 모델명을 자유롭게 설정할 수 있습니다.
    """

    _state = CircuitState.CLOSED
    _failure_count = 0
    _last_failure_time = 0.0
    _failure_threshold = 5
    _recovery_timeout = 60
    _lock = threading.Lock()  # 멀티스레드 환경에서 상태 변경 안전성 보장

    def __init__(self):
        self.provider = getattr(settings, "LLM_PROVIDER", "openai")
        self.timeout = float(getattr(settings, "LLM_TIMEOUT_SECONDS", 20))

        if self.provider == "gemini":
            self.api_key = getattr(settings, "GEMINI_API_KEY", "")
            self.model = getattr(settings, "GEMINI_MODEL", "gemini-2.0-flash")
        else:
            # 기본값: OpenAI
            self.api_key = getattr(settings, "OPENAI_API_KEY", "")
            self.base_url = getattr(settings, "OPENAI_BASE_URL", "https://api.openai.com/v1")
            self.model = getattr(settings, "OPENAI_MODEL", "gpt-4o-mini")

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
            if self.provider == "gemini":
                yield from self._stream_gemini(system_prompt, question, chat_history=chat_history)
            else:
                yield from self._stream_openai(system_prompt, question, chat_history=chat_history)
            self._on_success()
        except Exception:
            self._on_failure()
            logger.warning("LLM 스트림 호출 실패 (provider=%s)", self.provider, exc_info=True)
            yield self.get_fallback_response()

    # ============================================================
    # OpenAI 스트리밍
    # ============================================================

    def _stream_openai(
        self, system_prompt: str, question: str, chat_history: Optional[list] = None
    ) -> Generator[str, None, None]:
        """OpenAI API 스트리밍 호출 (대화 이력 포함)"""
        from openai import OpenAI

        client = OpenAI(api_key=self.api_key, base_url=self.base_url, timeout=self.timeout)

        # 메시지 배열 구성: [system, *이력, 현재 질문]
        messages = [{"role": "system", "content": system_prompt}]
        if chat_history:
            messages.extend(chat_history)
        messages.append({"role": "user", "content": question})

        stream = client.chat.completions.create(
            model=self.model,
            messages=messages,
            stream=True,
        )
        for chunk in stream:
            delta = chunk.choices[0].delta.content if chunk.choices else None
            if delta:
                yield delta

    # ============================================================
    # Gemini 스트리밍
    # ============================================================

    def _stream_gemini(
        self, system_prompt: str, question: str, chat_history: Optional[list] = None
    ) -> Generator[str, None, None]:
        """Google Gemini API 스트리밍 호출 (대화 이력 포함)"""
        import google.generativeai as genai

        genai.configure(api_key=self.api_key)

        # 대화 이력에서 system 메시지는 system_instruction에 통합
        gemini_history = []
        effective_system_prompt = system_prompt
        if chat_history:
            for msg in chat_history:
                if msg["role"] == "system":
                    # system 메시지(요약 등)는 프롬프트에 통합
                    effective_system_prompt += f"\n\n{msg['content']}"
                else:
                    role = "model" if msg["role"] == "assistant" else "user"
                    gemini_history.append({"role": role, "parts": [msg["content"]]})

        model = genai.GenerativeModel(
            model_name=self.model,
            system_instruction=effective_system_prompt,
        )

        if gemini_history:
            # Gemini multi-turn: 이력을 Content 형식으로 변환하여 start_chat 사용
            chat = model.start_chat(history=gemini_history)
            response = chat.send_message(question, stream=True)
        else:
            response = model.generate_content(question, stream=True)

        for chunk in response:
            # 안전 필터에 의해 차단된 청크는 text 속성이 없을 수 있음
            try:
                if chunk.text:
                    yield chunk.text
            except ValueError:
                # 안전 필터 차단 시 ValueError 발생 가능
                logger.warning("Gemini 안전 필터에 의해 응답 일부가 차단됨")
                continue

    # ============================================================
    # 오토 컴팩트: 대화 요약 생성
    # ============================================================

    # 컴팩트 임계값: 메시지가 이 수를 초과하면 오래된 메시지를 요약
    COMPACT_THRESHOLD = 20
    # 최근 유지할 메시지 수
    RECENT_MESSAGES_KEEP = 10

    def summarize_messages(self, messages: list) -> str:
        """대화 메시지 리스트를 LLM으로 요약한다 (비스트리밍).

        Args:
            messages: [{"role": "user"|"assistant", "content": "..."}]

        Returns:
            요약 텍스트 (실패 시 빈 문자열)
        """
        if not messages or not self.api_key:
            return ""

        # 요약 대상 텍스트 구성
        conversation_text = "\n".join(
            f"{'사용자' if m['role'] == 'user' else 'AI'}: {m['content'][:500]}"
            for m in messages
        )

        summary_prompt = (
            "다음 대화를 3~5문장으로 핵심만 요약해라. "
            "사용자의 관심사, 질문 패턴, 중요한 정보를 보존해라.\n\n"
            f"{conversation_text}"
        )

        try:
            if self.provider == "gemini":
                return self._summarize_gemini(summary_prompt)
            return self._summarize_openai(summary_prompt)
        except Exception:
            logger.warning("대화 요약 생성 실패", exc_info=True)
            return ""

    def _summarize_openai(self, prompt: str) -> str:
        """OpenAI API로 요약 생성 (비스트리밍)"""
        from openai import OpenAI

        client = OpenAI(api_key=self.api_key, base_url=self.base_url, timeout=self.timeout)
        response = client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": "대화 내용을 간결하게 요약하는 어시스턴트다."},
                {"role": "user", "content": prompt},
            ],
            stream=False,
            max_tokens=500,
        )
        return response.choices[0].message.content.strip() if response.choices else ""

    def _summarize_gemini(self, prompt: str) -> str:
        """Gemini API로 요약 생성 (비스트리밍)"""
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

    # ============================================================
    # 공통 헬퍼 메서드
    # ============================================================

    def get_fallback_response(self) -> str:
        return FALLBACK_RESPONSE

    @staticmethod
    def count_tokens(text: str, model: str = "gpt-4o-mini") -> int:
        """tiktoken으로 텍스트의 토큰 수를 계산한다.

        tiktoken 미설치 또는 미지원 모델일 경우 0을 반환한다.
        """
        try:
            import tiktoken
            # cl100k_base: GPT-4o, GPT-4o-mini 등 대부분의 최신 모델 호환
            try:
                encoding = tiktoken.encoding_for_model(model)
            except KeyError:
                encoding = tiktoken.get_encoding("cl100k_base")
            return len(encoding.encode(text))
        except ImportError:
            logger.debug("tiktoken 미설치 — 토큰 카운팅 건너뜀")
            return 0
        except Exception:
            logger.debug("토큰 카운팅 실패", exc_info=True)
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
                "너는 뉴스 도우미다. 기사 내용에 근거해 간결하게 답하라.\n"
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

    # ============================================================
    # Circuit Breaker 로직
    # ============================================================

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


# 하위 호환성을 위한 별칭
OpenAIService = LLMService
