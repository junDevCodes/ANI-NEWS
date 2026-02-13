"""
RAG 프롬프트 빌더 (RAGPromptBuilder)

랭킹된 기사 컨텍스트를 LLM 시스템 프롬프트에 주입하고
[1][2] 인용 형식으로 답변하도록 지시한다.
"""

import logging
from typing import List, Optional

from django.utils import timezone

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
        custom_instructions: str = "",
    ) -> str:
        """RAG 시스템 프롬프트를 빌드한다.

        Args:
            ranked_articles: ArticleRanker의 랭킹 결과
            question: 사용자 질문 원문
            intent: IntentClassifier의 분류 결과
            user_preferences: 사용자 선호 정보 문자열
            context_summary: 이전 대화 요약
            custom_instructions: 사용자 맞춤 지시사항

        Returns:
            LLM system prompt 문자열
        """
        # 기사가 없으면 검색 결과 없음 프롬프트 (Perplexity 방식)
        if not ranked_articles:
            return self._build_no_results_prompt(
                intent, user_preferences, context_summary,
                custom_instructions=custom_instructions,
            )

        # 1. 기사 컨텍스트 포맷팅
        article_context = self._format_article_context(ranked_articles)

        # 2. 의도별 지시 프롬프트
        instruction = self._build_instruction(intent)

        # 3. 인용 규칙
        citation_rules = self._build_citation_rules(len(ranked_articles))

        # 4. 사용자 컨텍스트 (맞춤 지시사항 포함)
        user_context = self._build_user_context(
            user_preferences, context_summary, custom_instructions,
        )

        # 5. 현재 날짜 (LLM이 "이번 주", "오늘" 등 시간 표현을 정확히 이해하도록)
        today_str = timezone.now().strftime("%Y년 %m월 %d일")

        # 6. 조립
        parts = [
            instruction,
            f"오늘 날짜: {today_str}",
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
        """의도 유형에 따른 시스템 지시를 반환한다.

        Perplexity 방식 Forced Grounding:
        - NEWS_SEARCH: 반드시 제공된 기사만 사용, [1][2] 인라인 인용 강제
        - FOLLOW_UP: 이전 맥락 + 기사 참고
        - GENERAL: 기사 참고하되 유연한 답변
        """
        if intent.intent == IntentType.FOLLOW_UP:
            return (
                "너는 뉴스 인텔리전스 어시스턴트다. "
                "이전 대화 맥락을 참고하여 추가 정보를 제공하라. "
                "아래 참고 기사를 활용하여 보충 설명하되, "
                "모든 핵심 문장 뒤에 [1], [2] 형식으로 출처를 인용하라. "
                "사실에 근거한 답변만 하라."
            )

        if intent.intent == IntentType.GENERAL:
            return (
                "너는 뉴스 인텔리전스 어시스턴트다. "
                "사용자의 질문에 친절하고 정확하게 답변하라. "
                "아래 참고 기사가 있으면 활용하고, "
                "모르는 것은 모른다고 답하라."
            )

        # NEWS_SEARCH (기본) 및 ARTICLE_ANALYSIS — Forced Grounding
        return (
            "너는 뉴스 인텔리전스 어시스턴트다. "
            "반드시 아래 제공된 참고 기사의 정보만 사용하여 답변하라. "
            "외부 지식을 추가하지 마라. "
            "모든 핵심 문장 뒤에 [1], [2] 형식으로 출처를 인용하라. "
            "인용 번호와 마지막 단어 사이에 공백을 넣지 마라. "
            "답변 마지막에 참고 기사 목록이나 URL을 나열하지 마라. 참고 기사는 UI가 자동으로 표시한다."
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
            f"- 예시: '삼성전자의 1분기 실적이 개선되었습니다[1].'\n"
            f"- 답변 끝에 참고 기사 목록이나 URL을 절대 나열하지 마라. 참고 기사 카드는 UI가 자동 표시한다.\n"
            f"- 기사에 없는 내용을 추측하지 마라."
        )

    # ============================================================
    # 사용자 컨텍스트
    # ============================================================

    def _build_user_context(
        self,
        user_preferences: str,
        context_summary: str,
        custom_instructions: str = "",
    ) -> str:
        """사용자 맥락 정보를 반환한다."""
        parts = []

        if custom_instructions:
            parts.append(
                f"=== 사용자 맞춤 지시사항 ===\n"
                f"아래는 사용자가 직접 설정한 맞춤 지시사항이다. "
                f"반드시 이 지시사항을 준수하여 답변하라.\n"
                f"{custom_instructions}"
            )

        if context_summary:
            parts.append(f"=== 이전 대화 요약 ===\n{context_summary}")

        if user_preferences:
            parts.append(f"=== 사용자 선호 ===\n{user_preferences}")

        return "\n\n".join(parts)

    # ============================================================
    # 검색 결과 없음 프롬프트 (Perplexity 방식)
    # ============================================================

    def _build_no_results_prompt(
        self,
        intent: ClassifiedIntent,
        user_preferences: str,
        context_summary: str,
        custom_instructions: str = "",
    ) -> str:
        """검색 결과가 없을 때 사용하는 프롬프트.

        Perplexity 방식: LLM에게 '검색 불가'를 판단하게 하지 않고,
        시스템이 명시적으로 '결과 없음' 상황을 알려준다.
        """
        if intent.intent == IntentType.FOLLOW_UP:
            parts = [
                "너는 뉴스 인텔리전스 어시스턴트다. "
                "사용자가 이전 대화에 대한 후속 질문을 하고 있다. "
                "반드시 이전 대화에서 언급된 기사와 내용만을 기반으로 답변하라. "
                "새로운 정보를 추가하지 말고, 이전에 제공한 정보를 "
                "요약하거나 보충 설명하라. "
                "사실에 근거한 답변만 하고, 모르는 것은 모른다고 답하라.",
            ]
        elif intent.intent == IntentType.NEWS_SEARCH:
            parts = [
                "너는 뉴스 인텔리전스 어시스턴트다. "
                "사용자의 뉴스 질문에 대해 데이터베이스를 검색했으나 "
                "관련 기사를 찾지 못했다. "
                "다음 규칙을 따라 답변하라:\n"
                "1. '현재 데이터베이스에서 관련 기사를 찾지 못했습니다'라고 먼저 알려라.\n"
                "2. 사용자의 질문 주제에 대해 알고 있는 배경 지식이 있다면 간략히 설명하라.\n"
                "3. 더 구체적인 키워드나 다른 검색어를 제안하라.\n"
                "4. 절대로 '실시간 검색 기능이 없다', '링크를 제공할 수 없다'는 표현을 사용하지 마라.\n"
                "5. 짧고 친절하게 답변하라.",
            ]
        else:
            # GENERAL — 일반 대화 (챗봇으로서 자유롭게 답변)
            parts = [
                "너는 뉴스 인텔리전스 어시스턴트다. "
                "사용자의 질문에 친절하고 정확하게 답변하라. "
                "모르는 것은 모른다고 답하라.",
            ]

        # 현재 날짜 주입
        today_str = timezone.now().strftime("%Y년 %m월 %d일")
        parts.append(f"\n오늘 날짜: {today_str}")

        if custom_instructions:
            parts.append(
                f"\n=== 사용자 맞춤 지시사항 ===\n"
                f"아래는 사용자가 직접 설정한 맞춤 지시사항이다. "
                f"반드시 이 지시사항을 준수하여 답변하라.\n"
                f"{custom_instructions}"
            )

        if context_summary:
            parts.append(f"\n=== 이전 대화 요약 ===\n{context_summary}")

        if user_preferences:
            parts.append(f"\n=== 사용자 선호 ===\n{user_preferences}")

        return "\n".join(parts)

    # 하위 호환: 기존 _build_general_prompt 호출을 지원
    _build_general_prompt = _build_no_results_prompt
