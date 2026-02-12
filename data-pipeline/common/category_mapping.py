"""카테고리 표준 코드/라벨 매핑 유틸리티."""

from __future__ import annotations

from typing import Dict, List

# 표준 코드 -> 표시 라벨
CANONICAL_CATEGORY_LABELS: Dict[str, str] = {
    "all": "전체",
    "IT_science": "IT/과학",
    "economy": "경제",
    "society": "사회",
    "politics": "정치",
    "world": "국제",
    "lifestyle": "생활문화",
    "culture": "문화",
    "sports": "스포츠",
    "entertainment": "연예",
    "industry": "산업",
    "health": "건강",
    "education": "교육",
    "incident": "사건사고",
    "welfare": "여성복지",
    "travel_leisure": "여행레저",
    "local": "지역",
    "hobby": "취미",
    "others": "기타",
}

# 표준 코드 -> 허용 alias (legacy 코드 포함)
CANONICAL_CATEGORY_ALIASES: Dict[str, List[str]] = {
    "all": ["all", "전체"],
    "IT_science": ["IT_science", "IT_과학", "IT·과학", "IT/과학", "it_science"],
    "economy": ["economy", "경제", "증권"],
    "society": ["society", "사회", "사회일반"],
    "politics": ["politics", "정치"],
    "world": ["world", "국제"],
    "lifestyle": ["lifestyle", "생활문화", "라이프스타일"],
    "culture": ["culture", "문화"],
    "sports": ["sports", "스포츠"],
    "entertainment": ["entertainment", "연예"],
    "industry": ["industry", "산업"],
    "health": ["health", "건강"],
    "education": ["education", "교육"],
    "incident": ["incident", "사건사고"],
    "welfare": ["welfare", "여성복지"],
    "travel_leisure": ["travel_leisure", "여행레저"],
    "local": ["local", "지역"],
    "hobby": ["hobby", "취미"],
    "others": ["others", "기타", "etc", "미분류"],
}


def _alias_key(value: str) -> str:
    text = (value or "").strip()
    if not text:
        return ""
    # 유사 표기(IT·과학 / IT/과학 / IT_과학) 매칭을 위해 구분자를 통일한다.
    text = text.replace(" ", "").replace("·", "_").replace("/", "_")
    return text.casefold()


_ALIAS_TO_CODE: Dict[str, str] = {}
for _code, _aliases in CANONICAL_CATEGORY_ALIASES.items():
    for _alias in _aliases:
        _ALIAS_TO_CODE[_alias_key(_alias)] = _code


def normalize_category(raw: str) -> Dict[str, str]:
    """입력 카테고리를 표준 코드/라벨로 정규화한다."""
    raw_text = (raw or "").strip()
    if not raw_text:
        return {"code": "", "label": ""}

    code = _ALIAS_TO_CODE.get(_alias_key(raw_text))
    if not code:
        # 미등록 카테고리는 원문을 그대로 유지해 데이터 유실을 막는다.
        return {"code": raw_text, "label": raw_text}

    return {"code": code, "label": CANONICAL_CATEGORY_LABELS.get(code, raw_text)}


def category_code_candidates(raw: str) -> List[str]:
    """DB 조회용 카테고리 후보 코드를 반환한다 (표준 + alias)."""
    normalized = normalize_category(raw)
    code = normalized["code"]
    if not code:
        return []

    candidates: List[str] = []
    for candidate in CANONICAL_CATEGORY_ALIASES.get(code, [code]):
        if candidate and candidate not in candidates:
            candidates.append(candidate)

    raw_text = (raw or "").strip()
    if raw_text and raw_text not in candidates:
        candidates.append(raw_text)

    return candidates
