"""
RAG 프롬프트 빌더 (RAGPromptBuilder)

랭킹된 기사 컨텍스트를 LLM 시스템 프롬프트에 주입하고
[1][2] 인용 형식으로 답변하도록 지시한다.
"""

import logging
from typing import List, Optional

from chat.services.article_ranker import RankedArticle
from chat.services.intent_classifier import ClassifiedIntent, IntentType

logger = logging.getLogger("chat")


class RAGPromptBuilder:
    """기사 컨텍스트를 LLM 프롬프트에 주입하는 빌더.

    주요 책임:
    - RankedArticle 리스트를 [1], [2] 형식으로 포맷팅
    - 의도별 시스템 프롬프트 변형 (뉴스 분석 / 일반 대화 / 후속 질문)
    - 토큰 제한 내에서 기사 컨텍스트 절단
    - 인용 규칙 및 답변 형식 지시
    """

    # 기사당 최대 컨텍스트 길이 (문자 수)
    MAX_ARTICLE_CONTENT_CHARS = 800
    # 전체 기사 컨텍스트 최대 길이 (문자 수, 약 4000 토큰)
    MAX_TOTAL_CONTEXT_CHARS = 8000

    # ============================================================
    # 메인 빌드 인터페이스
    # ============================================================

    def build(
        self,
        ranked_articles: List[RankedArticle],
        question: str,
        intent: ClassifiedIntent,
        user_preferences: str = "",
        context_summary: str = "",
    ) -> str:
        """RAG 시스템 프롬프트를 빌드한다.

        Args:
            ranked_articles: ArticleRanker의 랭킹 결과
            question: 사용자 질문 원문
            intent: IntentClassifier의 분류 결과
            user_preferences: 사용자 선호 정보 문자열
            context_summary: 이전 대화 요약

        Returns:
            LLM system prompt 문자열
        """
        # 기사가 없으면 일반 대화 프롬프트
        if not ranked_articles:
            return self._build_general_prompt(
                intent, user_preferences, context_summary,
            )

        # 1. 기사 컨텍스트 포맷팅
        article_context = self._format_article_context(ranked_articles)

        # 2. 의도별 지시 프롬프트
        instruction = self._build_instruction(intent)

        # 3. 인용 규칙
        citation_rules = self._build_citation_rules(len(ranked_articles))

        # 4. 사용자 컨텍스트
        user_context = self._build_user_context(user_preferences, context_summary)

        # 5. 조립
        parts = [
            instruction,
            "",
            "=== 참고 기사 ===",
            article_context,
            "",
            citation_rules,
        ]

        if user_context:
            parts.extend(["", user_context])

        return "\n".join(parts)

    # ============================================================
    # 기사 컨텍스트 포맷팅
    # ============================================================

    def _format_article_context(
        self, ranked_articles: List[RankedArticle]
    ) -> str:
        """기사를 [1], [2] 형식으로 포맷팅한다.

        각 기사: [번호] 제목 | 출처 | 작성일
        요약 또는 본문 앞부분
        URL
        """
        formatted = []
        total_chars = 0

        for item in ranked_articles:
            article = item.article

            # 요약 또는 본문 앞부분
            summary = article.summary.strip() if article.summary else ""
            if not summary:
                summary = (article.content or "")[:300].strip()

            # 기사당 최대 길이 적용
            if len(summary) > self.MAX_ARTICLE_CONTENT_CHARS:
                summary = summary[:self.MAX_ARTICLE_CONTENT_CHARS] + "..."

            # 내부 링크 생성 (ID가 없으면 원본 URL fallback)
            internal_url = f"/news/{article.id}" if article.id else article.url

            # 전체 컨텍스트 길이 제한
            entry = (
                f"[{item.rank}] {article.title}\n"
                f"출처: {article.source} | 날짜: {article.write_date}\n"
                f"{summary}\n"
                f"URL: {internal_url}"
            )

            if total_chars + len(entry) > self.MAX_TOTAL_CONTEXT_CHARS:
                # 제한 초과 시 남은 기사는 제목+URL만
                entry = (
                    f"[{item.rank}] {article.title}\n"
                    f"URL: {internal_url}"
                )
                if total_chars + len(entry) > self.MAX_TOTAL_CONTEXT_CHARS:
                    break  # 더 이상 추가 불가

            formatted.append(entry)
            total_chars += len(entry)

        return "\n\n".join(formatted)

    # ============================================================
    # 의도별 지시 프롬프트
    # ============================================================

    def _build_instruction(self, intent: ClassifiedIntent) -> str:
        """의도 유형에 따른 시스템 지시를 반환한다."""
        if intent.intent == IntentType.FOLLOW_UP:
            return (
                "너는 뉴스 인텔리전스 어시스턴트다. "
                "이전 대화 맥락을 참고하여 추가 정보를 제공하라. "
                "아래 참고 기사를 활용하여 보충 설명하되, "
                "사실에 근거한 답변만 하라."
            )

        if intent.intent == IntentType.GENERAL:
            return (
                "너는 뉴스 인텔리전스 어시스턴트다. "
                "사용자의 질문에 친절하고 정확하게 답변하라. "
                "아래 참고 기사가 있으면 활용하고, "
                "모르는 것은 모른다고 답하라."
            )

        # NEWS_SEARCH (기본) 및 ARTICLE_ANALYSIS
        return (
            "너는 뉴스 인텔리전스 어시스턴트다. "
            "아래 참고 기사를 분석하여 사용자의 질문에 답변하라. "
            "핵심 정보를 요약하고, 다양한 관점을 제시하며, "
            "사실에 근거한 답변만 하라."
        )

    # ============================================================
    # 인용 규칙
    # ============================================================

    def _build_citation_rules(self, article_count: int) -> str:
        """인용 형식 규칙을 반환한다."""
        refs = ", ".join(f"[{i}]" for i in range(1, min(article_count + 1, 6)))
        return (
            f"=== 인용 규칙 ===\n"
            f"- 답변에서 참고한 기사를 {refs} 형식으로 인용하라.\n"
            f"- 예시: '삼성전자의 1분기 실적이 개선되었습니다 [1].'\n"
            f"- 답변 마지막에 '참고 기사' 섹션으로 출처 URL을 나열하라.\n"
            f"- 기사에 없는 내용을 추측하지 마라."
        )

    # ============================================================
    # 사용자 컨텍스트
    # ============================================================

    def _build_user_context(
        self, user_preferences: str, context_summary: str
    ) -> str:
        """사용자 맥락 정보를 반환한다."""
        parts = []

        if context_summary:
            parts.append(f"=== 이전 대화 요약 ===\n{context_summary}")

        if user_preferences:
            parts.append(f"=== 사용자 선호 ===\n{user_preferences}")

        return "\n\n".join(parts)

    # ============================================================
    # 일반 대화 프롬프트 (기사 없음)
    # ============================================================

    def _build_general_prompt(
        self,
        intent: ClassifiedIntent,
        user_preferences: str,
        context_summary: str,
    ) -> str:
        """기사 없이 일반 대화용 프롬프트를 반환한다."""
        if intent.intent == IntentType.FOLLOW_UP:
            parts = [
                "너는 뉴스 인텔리전스 어시스턴트다. "
                "이전 대화 맥락을 참고하여 추가 정보를 보충 설명하라. "
                "사실에 근거한 답변만 하고, 모르는 것은 모른다고 답하라.",
            ]
        else:
            parts = [
                "너는 뉴스 인텔리전스 어시스턴트다. "
                "사용자의 질문에 친절하고 정확하게 답변하라. "
                "뉴스나 시사 관련 질문에는 일반적인 지식으로 답하되, "
                "모르는 것은 모른다고 답하라.",
            ]

        if context_summary:
            parts.append(f"\n=== 이전 대화 요약 ===\n{context_summary}")

        if user_preferences:
            parts.append(f"\n=== 사용자 선호 ===\n{user_preferences}")

        return "\n".join(parts)
