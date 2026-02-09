import enum
import logging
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
    ) -> Generator[str, None, None]:
        if self._is_circuit_open() or not self.api_key:
            yield self.get_fallback_response()
            return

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
                yield from self._stream_gemini(system_prompt, question)
            else:
                yield from self._stream_openai(system_prompt, question)
            self._on_success()
        except Exception:
            self._on_failure()
            logger.warning("LLM 스트림 호출 실패 (provider=%s)", self.provider, exc_info=True)
            yield self.get_fallback_response()

    # ============================================================
    # OpenAI 스트리밍
    # ============================================================

    def _stream_openai(self, system_prompt: str, question: str) -> Generator[str, None, None]:
        """OpenAI API 스트리밍 호출"""
        from openai import OpenAI

        client = OpenAI(api_key=self.api_key, base_url=self.base_url, timeout=self.timeout)
        stream = client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": question},
            ],
            stream=True,
        )
        for chunk in stream:
            delta = chunk.choices[0].delta.content if chunk.choices else None
            if delta:
                yield delta

    # ============================================================
    # Gemini 스트리밍
    # ============================================================

    def _stream_gemini(self, system_prompt: str, question: str) -> Generator[str, None, None]:
        """Google Gemini API 스트리밍 호출"""
        import google.generativeai as genai

        genai.configure(api_key=self.api_key)
        model = genai.GenerativeModel(
            model_name=self.model,
            system_instruction=system_prompt,
        )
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
    # 공통 헬퍼 메서드
    # ============================================================

    def get_fallback_response(self) -> str:
        return FALLBACK_RESPONSE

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
        cls._state = CircuitState.CLOSED
        cls._failure_count = 0

    @classmethod
    def _on_failure(cls):
        cls._failure_count += 1
        cls._last_failure_time = time.time()
        if cls._failure_count >= cls._failure_threshold:
            cls._state = CircuitState.OPEN
        elif cls._state == CircuitState.HALF_OPEN:
            cls._state = CircuitState.OPEN


# 하위 호환성을 위한 별칭
OpenAIService = LLMService
