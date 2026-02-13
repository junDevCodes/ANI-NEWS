"""
의도 분류 서비스 (IntentClassifier)

사용자 메시지를 분석하여 뉴스 검색 의도를 판별하고 검색 키워드를 추출한다.
2단계 전략: 규칙 기반 빠른 분류 + LLM function calling 정밀 분류.
"""

import enum
import json
import logging
import re
from dataclasses import dataclass, field
from typing import Optional

from django.conf import settings

logger = logging.getLogger("chat")


# ============================================================
# 의도 유형 정의
# ============================================================

class IntentType(enum.Enum):
    """사용자 메시지 의도 유형"""
    NEWS_SEARCH = "news_search"           # 뉴스 검색 필요
    GENERAL = "general"                   # 일반 대화/인사
    ARTICLE_ANALYSIS = "article_analysis" # 특정 기사 심화 분석
    FOLLOW_UP = "follow_up"              # 이전 대화 후속 질문


@dataclass
class ClassifiedIntent:
    """분류된 의도 결과"""
    intent: IntentType
    keywords: list = field(default_factory=list)     # 추출된 검색 키워드
    category: Optional[str] = None                   # 추론된 카테고리 코드
    time_range: Optional[str] = None                 # 시간 범위 (today/week/month)
    confidence: float = 0.0                          # 분류 신뢰도 (0.0 ~ 1.0)


# ============================================================
# 패턴 사전 정의
# ============================================================

# 인사/일반 대화 패턴
GREETING_PATTERNS = [
    "안녕", "하이", "ㅎㅇ", "ㅎㅎ", "hello", "hi", "hey",
    "반가워", "좋은 아침", "좋은 저녁", "수고",
]

# 일반 질문 패턴 (뉴스와 무관)
GENERAL_PATTERNS = [
    "뭐 할 수 있", "도움", "기능", "사용법", "설명해",
    "고마워", "감사", "ㄳ", "ㄱㅅ", "ok", "알겠",
    "잘 했", "좋아", "나이스",
]

# 후속 질문 패턴
FOLLOW_UP_PATTERNS = [
    "더 자세히", "다른 관점", "좀 더", "계속",
    "그래서", "근데", "그리고", "또",
    "다른 거", "비슷한", "추가로",
    "왜 그런", "어떻게 된",
    # 요약/정리 요청 (이전 컨텍스트 기반)
    "요약", "정리", "줄여", "짧게",
    # 이전 컨텍스트 참조
    "저거", "그거", "위에", "아까", "방금",
]

# 뉴스 검색 트리거 키워드
NEWS_TRIGGER_KEYWORDS = [
    "뉴스", "기사", "소식", "보도", "속보", "이슈",
    "최근", "오늘", "이번 주", "이번주", "이번 달", "요즘",
    "알려줘", "찾아줘", "검색", "보여줘", "있어?", "어때?",
    "동향", "전망", "분석", "추이", "상황", "현황",
    "관련", "대한", "에 대해",
    # 자연어 질문 패턴 — 트리거 보강
    "뭐야", "어떻게", "무슨", "왜", "언제", "뭐가",
    "있나", "있을까", "된 거", "링크", "줄래", "가져와",
]

# 카테고리 키워드 매핑 — 메시지에서 카테고리를 추론
CATEGORY_KEYWORDS = {
    "IT_science": [
        "IT", "기술", "AI", "인공지능", "반도체", "소프트웨어",
        "스타트업", "테크", "디지털", "클라우드", "GPT", "LLM",
        "삼성전자", "SK하이닉스", "네이버", "카카오", "구글", "애플",
        "컴퓨터", "스마트폰", "로봇", "자율주행",
    ],
    "economy": [
        "경제", "주식", "금리", "환율", "투자", "코스피", "코스닥",
        "부동산", "물가", "인플레이션", "GDP", "무역", "수출", "수입",
        "은행", "증권", "펀드", "채권", "달러", "원화", "비트코인",
        "기업", "실적", "매출", "영업이익",
    ],
    "society": [
        "사회", "교육", "범죄", "사건", "사고", "재판", "법원",
        "경찰", "검찰", "복지", "환경", "날씨", "재난", "의료",
        "건강", "인구", "출산", "고용", "실업",
    ],
    "politics": [
        "정치", "국회", "대통령", "여당", "야당", "선거", "투표",
        "정부", "장관", "법안", "개헌", "탄핵", "외교",
    ],
    "world": [
        "해외", "미국", "중국", "일본", "유럽", "국제", "UN",
        "러시아", "우크라이나", "대만", "동남아", "중동",
        "트럼프", "바이든", "시진핑",
    ],
    "sports": [
        "스포츠", "축구", "야구", "농구", "배구", "테니스",
        "올림픽", "월드컵", "리그", "경기", "선수", "감독",
        "KBO", "K리그", "NBA", "MLB", "EPL",
    ],
    "culture": [
        "문화", "영화", "음악", "드라마", "연예", "공연", "전시",
        "방송", "OTT", "넷플릭스", "K팝", "아이돌", "BTS",
        "책", "소설", "웹툰", "게임",
    ],
    "entertainment": [
        "연예", "아이돌", "배우", "가수", "예능", "방송",
    ],
}

# 시간 범위 키워드 매핑
TIME_RANGE_KEYWORDS = {
    "today": ["오늘", "금일", "방금", "아까", "지금"],
    "week": ["이번 주", "이번주", "금주", "최근", "최신", "요즘", "며칠",
             "주간", "이번주간", "지난주", "금주간", "이번 주간"],
    "month": ["이번 달", "이번달", "한 달", "최근 한달", "월간", "지난달", "지난 달"],
}


# ============================================================
# IntentClassifier 서비스
# ============================================================

class IntentClassifier:
    """사용자 메시지 의도를 분류하는 서비스.

    2단계 전략:
    - Stage 1: 규칙 기반 빠른 분류 (< 5ms, confidence ≥ 0.7이면 확정)
    - Stage 2: LLM function calling 정밀 분류 (~300ms, 모호한 경우에만)
    """

    # Stage 2로 넘기는 임계값 — 이 값 미만이면 LLM 호출
    CONFIDENCE_THRESHOLD = 0.7

    def __init__(self, provider: str = None, api_key: str = None, model: str = None):
        """
        Args:
            provider: LLM 제공자 ("openai" 또는 "gemini")
            api_key: LLM API 키 (없으면 settings에서 가져옴)
            model: LLM 모델명 (없으면 settings에서 가져옴)
        """
        self.provider = provider or getattr(settings, "LLM_PROVIDER", "openai")
        if self.provider == "gemini":
            self.api_key = api_key or getattr(settings, "GEMINI_API_KEY", "")
            self.model = model or getattr(settings, "GEMINI_MODEL", "gemini-2.0-flash")
        else:
            self.api_key = api_key or getattr(settings, "OPENAI_API_KEY", "")
            self.model = model or getattr(settings, "OPENAI_MODEL", "gpt-4o-mini")
        self.timeout = float(getattr(settings, "LLM_INTENT_TIMEOUT", 2))

    def classify(
        self, message: str, chat_history: list = None
    ) -> ClassifiedIntent:
        """사용자 메시지의 의도를 분류한다.

        Args:
            message: 사용자 메시지
            chat_history: 이전 대화 이력 [{"role": ..., "content": ...}]

        Returns:
            ClassifiedIntent 객체
        """
        if not message or not message.strip():
            return ClassifiedIntent(
                intent=IntentType.GENERAL,
                confidence=1.0,
            )

        normalized = message.strip().lower()

        # Stage 1: 규칙 기반 빠른 분류
        result = self._classify_rule_based(normalized, chat_history)

        if result.confidence >= self.CONFIDENCE_THRESHOLD:
            logger.debug(
                "의도 분류 (규칙): intent=%s, confidence=%.2f, keywords=%s",
                result.intent.value, result.confidence, result.keywords,
            )
            return result

        # Stage 2: LLM function calling 정밀 분류
        if self.api_key:
            try:
                llm_result = self._classify_with_llm(message, chat_history)
                if llm_result:
                    logger.debug(
                        "의도 분류 (LLM): intent=%s, keywords=%s",
                        llm_result.intent.value, llm_result.keywords,
                    )
                    return llm_result
            except Exception:
                logger.warning("LLM 의도 분류 실패, 규칙 기반 결과 사용", exc_info=True)

        # 폴백: 규칙 기반 결과 반환 (confidence가 낮더라도)
        # 모호한 경우 안전하게 NEWS_SEARCH로 처리
        if result.confidence < 0.5:
            return ClassifiedIntent(
                intent=IntentType.NEWS_SEARCH,
                keywords=self._extract_keywords_simple(message),
                category=self._infer_category(message),
                time_range=self._infer_time_range(message),
                confidence=0.5,
            )

        return result

    # ============================================================
    # Stage 1: 규칙 기반 분류
    # ============================================================

    def _classify_rule_based(
        self, normalized: str, chat_history: list = None
    ) -> ClassifiedIntent:
        """규칙 기반 빠른 의도 분류 (< 5ms)"""

        # 1. 인사 패턴 체크
        if self._matches_any(normalized, GREETING_PATTERNS):
            return ClassifiedIntent(
                intent=IntentType.GENERAL,
                confidence=0.95,
            )

        # 2. 후속 질문 패턴 체크 (대화 이력이 있으면 우선 판별)
        if chat_history and self._is_follow_up(normalized, chat_history):
            return ClassifiedIntent(
                intent=IntentType.FOLLOW_UP,
                keywords=self._extract_keywords_simple(normalized),
                confidence=0.85,
            )

        # 3. 일반 질문 패턴 체크 (뉴스와 무관한 질문 — 감사/도움/사용법 등)
        if self._matches_any(normalized, GENERAL_PATTERNS):
            return ClassifiedIntent(
                intent=IntentType.GENERAL,
                confidence=0.85,
            )

        # 4. 뉴스 검색 트리거 체크
        news_score = self._calculate_news_score(normalized)
        if news_score >= 2:
            # 트리거 2개 이상 → 높은 확신
            return ClassifiedIntent(
                intent=IntentType.NEWS_SEARCH,
                keywords=self._extract_keywords_simple(normalized),
                category=self._infer_category(normalized),
                time_range=self._infer_time_range(normalized),
                confidence=min(0.6 + news_score * 0.1, 0.95),
            )
        elif news_score == 1:
            # 트리거 1개 → 카테고리 키워드 매칭 여부로 확신도 분기
            inferred_category = self._infer_category(normalized)
            return ClassifiedIntent(
                intent=IntentType.NEWS_SEARCH,
                keywords=self._extract_keywords_simple(normalized),
                category=inferred_category,
                time_range=self._infer_time_range(normalized),
                confidence=0.75 if inferred_category is not None else 0.65,
            )

        # 5. 짧은 메시지 (5자 이하)는 일반 대화로 추정
        if len(normalized) <= 5:
            return ClassifiedIntent(
                intent=IntentType.GENERAL,
                confidence=0.6,
            )

        # 6. 긴 메시지인데 패턴 매칭 안 됨 → 모호 (confidence 낮게)
        return ClassifiedIntent(
            intent=IntentType.NEWS_SEARCH,
            keywords=self._extract_keywords_simple(normalized),
            category=self._infer_category(normalized),
            time_range=self._infer_time_range(normalized),
            confidence=0.45,
        )

    def _matches_any(self, text: str, patterns: list) -> bool:
        """텍스트가 패턴 목록 중 하나라도 포함하는지 확인"""
        return any(p in text for p in patterns)

    def _is_follow_up(self, text: str, chat_history: list) -> bool:
        """후속 질문인지 판별.

        후속 패턴이 매칭되더라도 뉴스 검색 의도가 강하면(news_score >= 3)
        FOLLOW_UP이 아닌 NEWS_SEARCH로 분류되도록 False를 반환한다.

        예시:
        - "저거 요약좀" → 후속 패턴 매칭 + 뉴스 의도 약함 → True (FOLLOW_UP)
        - "요약 말고 반도체 뉴스 보여줘" → 후속 패턴 + 뉴스 의도 강함 → False (NEWS_SEARCH)
        """
        if not chat_history:
            return False
        last = chat_history[-1]
        if not last:
            return False
        # 후속 질문 패턴 매칭
        if self._matches_any(text, FOLLOW_UP_PATTERNS):
            # 뉴스 검색 의도가 강하면 FOLLOW_UP 대신 NEWS_SEARCH로 분류
            # 임계값 3: "알려줘"+"줘" 부분 문자열 중복 매칭(2점)을 넘어야 함
            if self._calculate_news_score(text) >= 3:
                return False
            return True
        # 매우 짧은 메시지 (3자 이하)이고 이전 대화가 있으면 후속으로 추정
        if len(text) <= 3 and last.get("role") == "assistant":
            return True
        return False

    def _calculate_news_score(self, text: str) -> int:
        """뉴스 검색 트리거 점수 계산 (매칭된 트리거 수)"""
        score = 0
        for keyword in NEWS_TRIGGER_KEYWORDS:
            if keyword in text:
                score += 1
        # 카테고리 키워드가 포함되면 추가 점수 (2개 이상이면 보너스)
        cat_match_count = 0
        for cat_keywords in CATEGORY_KEYWORDS.values():
            matched = sum(1 for kw in cat_keywords if kw.lower() in text)
            cat_match_count += matched
        if cat_match_count >= 2:
            score += 2
        elif cat_match_count == 1:
            score += 1
        return score

    def _extract_keywords_simple(self, text: str) -> list:
        """규칙 기반 키워드 추출 — 불용어 제거 후 핵심 단어 반환.

        빈 키워드 방지 전략:
        1차: 불용어 제거 + 숫자 단위 필터 후 2글자 이상 단어
        2차: 카테고리 키워드 매핑에서 매칭 보충
        3차: 원본 메시지에서 2글자 이상 단어 강제 추출
        """
        # 불용어 목록 — 뉴스 메타 표현 + 액션 동사 + 조사
        stopwords = {
            "뉴스", "기사", "소식", "알려줘", "찾아줘", "보여줘", "검색",
            "해줘", "해 줘", "할 수", "있어", "없어", "좀", "제발",
            "최근", "최신", "오늘", "이번", "관련", "대한", "에 대해",
            "주", "달", "년", "의", "에", "을", "를", "이", "가",
            "는", "은", "와", "과", "로", "으로", "에서",
            # 액션 동사 (검색 의도 자체를 키워드로 쓰면 안 됨)
            "가져와줘", "가져와", "줘봐", "줄래", "해봐",
            "요약", "정리", "설명", "분석",
        }

        # 공백으로 분리
        words = re.split(r'\s+', text.strip())

        # 1차: 불용어 제거, 숫자+단위 필터, 최소 길이 필터
        keywords = []
        for word in words:
            # 특수문자 제거
            cleaned = re.sub(r'[^\w가-힣]', '', word)
            if len(cleaned) < 2:
                continue
            if cleaned.lower() in stopwords:
                continue
            # 숫자로 시작하는 단어 필터 (5개, 3건, 10편 등 메타 정보)
            if cleaned[0].isdigit():
                continue
            keywords.append(cleaned)

        # 2차: 키워드가 비어있으면 카테고리 키워드 매핑에서 보충
        if not keywords:
            for cat_keywords in CATEGORY_KEYWORDS.values():
                for kw in cat_keywords:
                    if kw.lower() in text.lower() and kw not in keywords:
                        keywords.append(kw)
                        if len(keywords) >= 3:
                            break
                if len(keywords) >= 3:
                    break

        # 3차 불필요: Stage 1과 동일 필터이므로 결과가 같음.
        # 키워드가 비어있어도 views.py에서 time_range fallback으로 최신 기사 검색 가능.

        # 최대 5개 반환
        return keywords[:5]

    def _infer_category(self, text: str) -> Optional[str]:
        """메시지에서 카테고리를 추론"""
        best_category = None
        best_count = 0

        for category, keywords in CATEGORY_KEYWORDS.items():
            count = sum(1 for kw in keywords if kw.lower() in text)
            if count > best_count:
                best_count = count
                best_category = category

        return best_category if best_count > 0 else None

    def _infer_time_range(self, text: str) -> Optional[str]:
        """메시지에서 시간 범위를 추론"""
        for time_range, keywords in TIME_RANGE_KEYWORDS.items():
            if any(kw in text for kw in keywords):
                return time_range
        return None

    # ============================================================
    # Stage 2: LLM Function Calling 분류
    # ============================================================

    # 카테고리 목록 (LLM에 전달)
    _CATEGORY_CODES = [
        "IT_science", "economy", "society", "politics", "world",
        "culture", "sports", "entertainment", "opinion", "lifestyle",
    ]

    def _classify_with_llm(
        self, message: str, chat_history: list = None
    ) -> Optional[ClassifiedIntent]:
        """LLM function calling으로 정밀 의도 분류"""
        if self.provider == "gemini":
            return self._classify_with_gemini(message, chat_history)
        return self._classify_with_openai(message, chat_history)

    def _classify_with_openai(
        self, message: str, chat_history: list = None
    ) -> Optional[ClassifiedIntent]:
        """OpenAI function calling으로 의도 분류"""
        from openai import OpenAI

        client = OpenAI(
            api_key=self.api_key,
            base_url=getattr(settings, "OPENAI_BASE_URL", "https://api.openai.com/v1"),
            timeout=self.timeout,
        )

        tools = [{
            "type": "function",
            "function": {
                "name": "classify_user_intent",
                "description": "사용자 메시지의 의도를 분류하고 뉴스 검색 키워드를 추출한다",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "intent": {
                            "type": "string",
                            "enum": ["news_search", "general", "follow_up"],
                            "description": "news_search: 뉴스/시사 검색이 필요한 질문, general: 인사/잡담/기능질문, follow_up: 이전 대화의 후속 질문",
                        },
                        "keywords": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "뉴스 검색에 사용할 핵심 키워드 (1~5개, news_search일 때만)",
                        },
                        "category": {
                            "type": "string",
                            "enum": self._CATEGORY_CODES,
                            "description": "추론된 뉴스 카테고리 (해당되는 경우에만)",
                        },
                        "time_range": {
                            "type": "string",
                            "enum": ["today", "week", "month"],
                            "description": "시간 범위 (언급된 경우에만)",
                        },
                    },
                    "required": ["intent", "keywords"],
                },
            },
        }]

        # 메시지 구성
        messages = [
            {
                "role": "system",
                "content": (
                    "사용자 메시지의 의도를 분류하라. "
                    "뉴스, 시사, 경제, 정치 등에 대한 질문은 news_search로 분류하라. "
                    "특정 인물, 기업, 사건, 국가에 대한 질문도 news_search로 분류하라. "
                    "인사, 감사, 기능 질문 등은 general로 분류하라. "
                    "이전 대화의 후속 질문은 follow_up으로 분류하라."
                ),
            },
        ]
        # 최근 대화 이력 2개만 포함 (토큰 절약)
        if chat_history:
            for msg in chat_history[-2:]:
                messages.append({"role": msg["role"], "content": msg["content"][:200]})
        messages.append({"role": "user", "content": message})

        response = client.chat.completions.create(
            model=self.model,
            messages=messages,
            tools=tools,
            tool_choice={"type": "function", "function": {"name": "classify_user_intent"}},
            max_tokens=150,
        )

        # function calling 결과 파싱
        choice = response.choices[0]
        if choice.message.tool_calls:
            call = choice.message.tool_calls[0]
            args = json.loads(call.function.arguments)
            return self._parse_llm_result(args)

        return None

    def _classify_with_gemini(
        self, message: str, chat_history: list = None
    ) -> Optional[ClassifiedIntent]:
        """Gemini로 의도 분류 (구조화된 프롬프트 사용)"""
        import google.generativeai as genai

        genai.configure(api_key=self.api_key)

        # Gemini는 function calling 대신 구조화된 프롬프트 사용
        prompt = (
            "다음 사용자 메시지의 의도를 JSON으로 분류하라.\n\n"
            f"메시지: {message}\n\n"
            "응답 형식 (JSON만 출력):\n"
            '{"intent": "news_search|general|follow_up", '
            '"keywords": ["키워드1", "키워드2"], '
            '"category": "IT_science|economy|society|...|null", '
            '"time_range": "today|week|month|null"}\n\n'
            "규칙:\n"
            "- 뉴스/시사 관련 질문 → news_search\n"
            "- 인사/잡담/기능 질문 → general\n"
            "- 이전 대화 후속 → follow_up\n"
        )

        model = genai.GenerativeModel(model_name=self.model)
        response = model.generate_content(prompt)

        try:
            text = response.text.strip()
            # JSON 추출 (코드 블록 감싸기 대응)
            if "```" in text:
                text = text.split("```")[1]
                if text.startswith("json"):
                    text = text[4:]
            args = json.loads(text.strip())
            return self._parse_llm_result(args)
        except (ValueError, json.JSONDecodeError, IndexError):
            logger.warning("Gemini 의도 분류 JSON 파싱 실패: %s", response.text[:200])
            return None

    def _parse_llm_result(self, args: dict) -> ClassifiedIntent:
        """LLM 결과를 ClassifiedIntent로 변환"""
        intent_str = args.get("intent", "news_search")
        intent_map = {
            "news_search": IntentType.NEWS_SEARCH,
            "general": IntentType.GENERAL,
            "follow_up": IntentType.FOLLOW_UP,
            "article_analysis": IntentType.ARTICLE_ANALYSIS,
        }
        intent = intent_map.get(intent_str, IntentType.NEWS_SEARCH)

        keywords = args.get("keywords", [])
        if isinstance(keywords, str):
            keywords = [keywords]
        # 키워드 최대 5개, 빈 문자열 제거
        keywords = [k.strip() for k in keywords if k and k.strip()][:5]

        category = args.get("category")
        if category and category not in self._CATEGORY_CODES:
            category = None

        time_range = args.get("time_range")
        if time_range and time_range not in ("today", "week", "month"):
            time_range = None

        return ClassifiedIntent(
            intent=intent,
            keywords=keywords,
            category=category,
            time_range=time_range,
            confidence=0.9,  # LLM 분류는 높은 신뢰도
        )
