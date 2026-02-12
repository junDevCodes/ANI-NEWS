"""일일 리포트 키워드 추출 유틸."""

import math
import logging
import re
from collections import Counter
from typing import Callable, Dict, List, Sequence, Tuple

TOKEN_PATTERN = re.compile(r"[가-힣]{2,}|[A-Za-z][A-Za-z0-9+#.-]{1,}")
HANGUL_ONLY_PATTERN = re.compile(r"^[가-힣]+$")

TOKENIZER_AUTO = "auto"
TOKENIZER_KONLPY = "konlpy"
TOKENIZER_RULE = "rule"
VALID_TOKENIZER_MODES = {TOKENIZER_AUTO, TOKENIZER_KONLPY, TOKENIZER_RULE}

logger = logging.getLogger("spark_daily_report")

DEFAULT_STOPWORDS = {
    "뉴스",
    "속보",
    "종합",
    "단독",
    "기자",
    "오늘",
    "내일",
    "발표",
    "관련",
    "대한",
    "통해",
    "위해",
    "추진",
    "단계",
    "정치",
    "경제",
    "사회",
    "생활문화",
    "산업",
    "증권",
    "국제",
}

DEFAULT_SYNONYMS: Dict[str, str] = {
    "인공지능": "AI",
    "ai": "AI",
    "a.i": "AI",
    "코스피": "코스피",
    "kospi": "코스피",
    "코스닥": "코스닥",
    "kosdaq": "코스닥",
}

TITLE_SYNONYM_REPLACEMENTS: Tuple[Tuple[str, str], ...] = (
    ("인공지능", "AI"),
    ("a.i", "AI"),
)

PARTICLE_SUFFIXES = (
    "으로",
    "에서",
    "에게",
    "으로",
    "은",
    "는",
    "이",
    "가",
    "을",
    "를",
    "에",
    "의",
    "와",
    "과",
    "도",
    "만",
    "로",
)

try:  # pragma: no cover - 의존성 유무에 따라 분기
    from konlpy.tag import Okt  # type: ignore
except Exception:  # pragma: no cover
    Okt = None  # type: ignore

_OKT_INSTANCE = None


def _resolve_tokenizer_mode(tokenizer_mode: str | None) -> str:
    mode = str(tokenizer_mode or TOKENIZER_AUTO).strip().lower()
    if mode not in VALID_TOKENIZER_MODES:
        return TOKENIZER_AUTO
    return mode


def _get_okt():
    global _OKT_INSTANCE
    if Okt is None:
        return None
    if _OKT_INSTANCE is None:
        _OKT_INSTANCE = Okt()
    return _OKT_INSTANCE


def _strip_korean_particle(token: str, min_token_len: int = 2) -> str:
    """한글 토큰 말미의 조사(은/는/이/가/에...)를 제거한다."""
    if len(token) < 3:
        return token
    if not HANGUL_ONLY_PATTERN.fullmatch(token):
        return token

    for suffix in PARTICLE_SUFFIXES:
        if not token.endswith(suffix):
            continue
        if len(suffix) == 1 and len(token) < 4:
            continue
        stripped_len = len(token) - len(suffix)
        if stripped_len >= max(2, min_token_len):
            return token[:stripped_len]
    return token


def _normalize_token(token: str, min_token_len: int = 2) -> str:
    """토큰 정규화를 수행한다."""
    cleaned = token.strip()
    if not cleaned:
        return ""
    stripped = _strip_korean_particle(cleaned, min_token_len=min_token_len)
    mapped = DEFAULT_SYNONYMS.get(stripped.lower(), stripped)
    if re.fullmatch(r"[A-Za-z0-9+#.-]+", mapped):
        return mapped.upper()
    return mapped


def _pre_normalize_title_text(title: str) -> str:
    """토크나이즈 전 제목 문자열을 1차 정규화한다."""
    normalized = title
    for source, target in TITLE_SYNONYM_REPLACEMENTS:
        if source.lower() == source:
            normalized = re.sub(re.escape(source), target, normalized, flags=re.IGNORECASE)
        else:
            normalized = normalized.replace(source, target)
    return normalized


def _is_valid_token(token: str, min_token_len: int = 2) -> bool:
    """유효 키워드 여부를 검사한다."""
    if not token:
        return False
    # 대문자 약어(AI/IT 등)는 최소 길이 제한에서 예외로 처리한다.
    if len(token) < min_token_len and not re.fullmatch(r"[A-Z]{2,}", token):
        return False
    if token.lower() in DEFAULT_STOPWORDS:
        return False
    if re.fullmatch(r"\d+", token):
        return False
    return True


def _extract_title_tokens_rule(title: str) -> List[str]:
    """정규식 기반 토크나이저."""
    if not title:
        return []
    return TOKEN_PATTERN.findall(title)


def _extract_title_tokens_konlpy(title: str) -> List[str]:
    """koNLPy(Okt) 기반 토크나이저."""
    if not title:
        return []
    okt = _get_okt()
    if okt is None:
        raise RuntimeError("koNLPy를 사용할 수 없습니다.")

    allowed_pos = {"Noun", "Alpha", "Number"}
    tokens: List[str] = []
    for token, pos in okt.pos(title, norm=True, stem=True):
        if pos in allowed_pos:
            tokens.append(token)
    return tokens


def _extract_title_tokens(title: str, tokenizer_mode: str = TOKENIZER_AUTO) -> List[str]:
    """선택한 모드에 따라 제목 토큰을 추출한다."""
    mode = _resolve_tokenizer_mode(tokenizer_mode)
    if mode == TOKENIZER_RULE:
        return _extract_title_tokens_rule(title)

    if mode == TOKENIZER_KONLPY:
        try:
            logger.debug("키워드 토크나이저: konlpy")
            return _extract_title_tokens_konlpy(title)
        except Exception:
            logger.warning("koNLPy 토크나이즈 실패, 규칙 기반으로 fallback합니다.")
            return _extract_title_tokens_rule(title)

    try:
        tokens = _extract_title_tokens_konlpy(title)
        if tokens:
            logger.debug("키워드 토크나이저: konlpy(auto)")
            return tokens
    except Exception:
        pass
    logger.debug("키워드 토크나이저: rule(auto fallback)")
    return _extract_title_tokens_rule(title)


def build_keyword_doc_freq(
    articles: Sequence[Dict],
    iter_keywords: Callable[[Dict], List[str]] | None = None,
    tokenizer_mode: str = TOKENIZER_AUTO,
    min_token_len: int = 2,
) -> Counter[str]:
    """기사 목록에서 키워드 문서빈도(df)를 계산한다."""
    doc_freq: Counter[str] = Counter()
    for article in articles:
        seen: set[str] = set()

        title = _pre_normalize_title_text(str(article.get("title") or "").strip())
        for token in _extract_title_tokens(title, tokenizer_mode=tokenizer_mode):
            normalized = _normalize_token(token, min_token_len=min_token_len)
            if _is_valid_token(normalized, min_token_len=min_token_len):
                seen.add(normalized)

        if iter_keywords is not None:
            for keyword in iter_keywords(article):
                normalized = _normalize_token(str(keyword), min_token_len=min_token_len)
                if _is_valid_token(normalized, min_token_len=min_token_len):
                    seen.add(normalized)

        for token in seen:
            doc_freq[token] += 1
    return doc_freq


def extract_top_keywords(
    articles: Sequence[Dict],
    top_n: int = 10,
    min_df: int = 2,
    iter_keywords: Callable[[Dict], List[str]] | None = None,
    tokenizer_mode: str = TOKENIZER_AUTO,
    min_token_len: int = 2,
) -> List[Tuple[str, int]]:
    """기사 목록에서 상위 키워드를 계산한다."""
    if not articles:
        return []

    doc_freq = build_keyword_doc_freq(
        articles,
        iter_keywords=iter_keywords,
        tokenizer_mode=tokenizer_mode,
        min_token_len=min_token_len,
    )

    filtered = [(token, count) for token, count in doc_freq.items() if count >= min_df]
    filtered.sort(key=lambda item: (-item[1], item[0]))

    if filtered:
        return filtered[:top_n]

    fallback = sorted(doc_freq.items(), key=lambda item: (-item[1], item[0]))
    return fallback[:top_n]


def extract_trending_keywords(
    articles: Sequence[Dict],
    baseline_articles: Sequence[Dict] | None = None,
    top_n: int = 10,
    min_df: int = 2,
    baseline_days: int = 7,
    iter_keywords: Callable[[Dict], List[str]] | None = None,
    tokenizer_mode: str = TOKENIZER_AUTO,
    min_token_len: int = 2,
) -> List[Tuple[str, int]]:
    """기사 목록에서 상승 추세 키워드를 계산한다."""
    if not articles:
        return []

    top_keywords = extract_top_keywords(
        articles=articles,
        top_n=top_n,
        min_df=min_df,
        iter_keywords=iter_keywords,
        tokenizer_mode=tokenizer_mode,
        min_token_len=min_token_len,
    )
    if not baseline_articles or baseline_days <= 0:
        return top_keywords

    today_df = build_keyword_doc_freq(
        articles,
        iter_keywords=iter_keywords,
        tokenizer_mode=tokenizer_mode,
        min_token_len=min_token_len,
    )
    baseline_df = build_keyword_doc_freq(
        baseline_articles,
        iter_keywords=iter_keywords,
        tokenizer_mode=tokenizer_mode,
        min_token_len=min_token_len,
    )

    scored: List[Tuple[str, int, float]] = []
    for token, today_count in today_df.items():
        if today_count < min_df:
            continue
        baseline_avg = baseline_df.get(token, 0) / float(baseline_days)
        trend_score = (today_count - baseline_avg) * math.log1p(today_count)
        if trend_score > 0:
            scored.append((token, today_count, trend_score))

    scored.sort(key=lambda item: (-item[2], -item[1], item[0]))
    if not scored:
        return top_keywords

    return [(token, count) for token, count, _score in scored[:top_n]]
