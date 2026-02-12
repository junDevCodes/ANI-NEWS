"""
기사 AI 요약 서비스 (SummarizeService)

GMS 프록시 Gemini 2.5 Flash Lite로 뉴스 본문을
구조화된 JSON 요약으로 변환한다.
요약은 DB에 영구 저장하여 기사당 API 호출을 최대 1회로 제한한다.
"""

import json
import logging

import requests
from django.conf import settings

logger = logging.getLogger("articles")

SYSTEM_PROMPT = (
    "당신은 뉴스 요약 전문가입니다. 주어진 뉴스 기사를 분석하여 아래 JSON 형식으로 요약하세요.\n"
    "\n"
    "반드시 아래 JSON 형식만 출력하세요. 다른 텍스트는 절대 포함하지 마세요.\n"
    "\n"
    "{\n"
    '  "headline": "핵심 한 줄 요약 (30자 이내)",\n'
    '  "summary": "전체 내용 3~4문장 요약 (150~250자)",\n'
    '  "key_facts": [\n'
    '    {"label": "지표/항목명", "value": "수치/값", "change": "up|down|neutral"}\n'
    "  ],\n"
    '  "key_points": [\n'
    '    "핵심 포인트 1",\n'
    '    "핵심 포인트 2"\n'
    "  ]\n"
    "}\n"
    "\n"
    "규칙:\n"
    "- headline: 기사의 핵심을 한 줄로 요약 (30자 이내)\n"
    "- summary: 핵심 사실과 수치 위주로 3~4문장 작성 (150~250자)\n"
    "- key_facts: 반드시 구체적인 숫자/수치/금액/퍼센트/스코어가 포함된 항목만 넣으세요. 최대 5개까지만.\n"
    "  - 예시(O): 코스피 2,680.27, 환율 1,380원, 득점 3:1, 매출 120억원, 실업률 3.2%\n"
    "  - 예시(X): 항소 여부, 무죄판결, 협력 모색, 정책 발표 → 이런 텍스트는 key_facts에 넣지 마세요\n"
    "  - 숫자가 없는 기사는 반드시 빈 배열 []로 두세요\n"
    "  - 수치가 많은 기사는 가장 중요한 5개만 선별하세요\n"
    '  - change: 증가/긍정="up", 감소/부정="down", 해당없음="neutral"\n'
    "- key_points: 핵심 포인트 2~4개를 간결한 문장으로\n"
    "- 과장, 의견, 추측 금지\n"
    '- "이 기사는~", "~에 따르면" 같은 불필요한 서론 금지\n'
    "- 이미지 캡션, 관련기사 목록 등 본문과 무관한 텍스트 무시"
)

GEMINI_MODEL = "gemini-2.5-flash-lite"
GEMINI_URL = (
    "https://gms.ssafy.io/gmsapi/"
    "generativelanguage.googleapis.com/v1beta/"
    f"models/{GEMINI_MODEL}:generateContent"
)


class SummarizeService:
    MAX_CONTENT_LENGTH = 4000  # 비용 절약 + 핵심 내용은 앞부분에 집중

    def summarize(self, article) -> str | None:
        """ai_summary가 이미 있으면 그대로 반환, 없으면 생성 후 DB 저장."""
        if article.ai_summary:
            return article.ai_summary

        content = (article.content or "")[:self.MAX_CONTENT_LENGTH]
        if not content.strip():
            return None

        summary = self._call_gemini(content)
        if summary:
            article.ai_summary = summary
            article.save(update_fields=["ai_summary"])
        return summary

    def _call_gemini(self, content: str) -> str | None:
        api_key = getattr(settings, "GMS_KEY", "")
        if not api_key:
            logger.warning("GMS_KEY 미설정 — AI 요약 생성 불가")
            return None

        try:
            resp = requests.post(
                GEMINI_URL,
                headers={
                    "Content-Type": "application/json",
                    "x-goog-api-key": api_key,
                },
                json={
                    "system_instruction": {
                        "parts": [{"text": SYSTEM_PROMPT}]
                    },
                    "contents": [
                        {"parts": [{"text": content}]}
                    ],
                    "generationConfig": {
                        "temperature": 0.2,
                        "maxOutputTokens": 1024,
                        "responseMimeType": "application/json",
                    },
                },
                timeout=15,
            )
            resp.raise_for_status()
            raw = resp.json()["candidates"][0]["content"]["parts"][0]["text"].strip()

            # JSON 유효성 검증
            json.loads(raw)
            return raw
        except Exception:
            logger.warning("AI 요약 생성 실패", exc_info=True)
            return None
