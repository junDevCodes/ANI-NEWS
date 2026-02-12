"""메시지 스키마 검증 유틸리티.

Kafka/HTTP 경계를 통과하는 뉴스 메시지를 표준 스키마로 정규화한다.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List
from urllib.parse import urlparse

from common.category_mapping import normalize_category
from common.url_utils import canonicalize_url


class MessageValidationError(ValueError):
    """메시지 유효성 검증 실패 예외."""


@dataclass(frozen=True)
class NormalizedMessage:
    """정규화된 뉴스 메시지 모델."""

    title: str
    link: str
    summary: str
    content: str
    image_url: str
    published: str
    author: str
    source_name: str
    category: str
    category_label: str
    canonical_url: str
    keywords: List[str]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "title": self.title,
            "link": self.link,
            "summary": self.summary,
            "content": self.content,
            "image_url": self.image_url,
            "published": self.published,
            "author": self.author,
            "source_name": self.source_name,
            "category": self.category,
            "category_label": self.category_label,
            "canonical_url": self.canonical_url,
            "keywords": self.keywords,
        }


def normalize_message(payload: Dict[str, Any]) -> Dict[str, Any]:
    """외부 입력 메시지를 내부 표준 스키마로 정규화한다."""
    if not isinstance(payload, dict):
        raise MessageValidationError("메시지는 JSON 객체(dict)여야 합니다.")

    title = _norm_text(payload.get("title"), max_len=300)
    link = _norm_text(payload.get("link"), max_len=500)
    if not title:
        raise MessageValidationError("title 필드는 필수입니다.")
    if not link:
        raise MessageValidationError("link 필드는 필수입니다.")
    if not _is_http_url(link):
        raise MessageValidationError("link는 http/https URL이어야 합니다.")

    summary = _norm_text(payload.get("summary"), max_len=500)
    content = _norm_text(payload.get("content"), max_len=20000) or summary
    image_url = _norm_text(payload.get("image_url"), max_len=500)


    category_info = normalize_category(_norm_text(payload.get("category"), max_len=50))

    canonical_url = canonicalize_url(link)

    normalized = NormalizedMessage(
        title=title,
        link=link,
        summary=summary,
        content=content,
        image_url=image_url,
        published=_norm_date(payload.get("published")),
        author=_norm_text(payload.get("author"), max_len=255),
        source_name=_norm_text(payload.get("source_name"), max_len=255),
        category=_norm_text(category_info["code"], max_len=50),
        category_label=_norm_text(category_info["label"], max_len=50),
        canonical_url=_norm_text(canonical_url, max_len=700) or link,
        keywords=_normalize_keywords(payload.get("keywords")),
    )
    return normalized.to_dict()


def _norm_text(value: Any, max_len: int) -> str:
    if value is None:
        return ""
    text = str(value).strip()
    if len(text) > max_len:
        return text[:max_len]
    return text


def _norm_date(value: Any) -> str:
    """날짜 문자열을 ISO 8601 형식(YYYY-MM-DDTHH:MM:SS)으로 정규화한다."""
    if not value:
        return ""
    text = str(value).strip()
    # "YYYY-MM-DD HH:MM:SS" -> "YYYY-MM-DDTHH:MM:SS"
    return text.replace(" ", "T")



def _normalize_keywords(value: Any) -> List[str]:
    if value is None:
        return []
    if isinstance(value, str):
        raw = [part.strip() for part in value.split(",")]
    elif isinstance(value, list):
        raw = [str(part).strip() for part in value]
    else:
        return []

    deduped: List[str] = []
    seen = set()
    for keyword in raw:
        if not keyword:
            continue
        normalized = keyword[:50]
        lowered = normalized.casefold()
        if lowered in seen:
            continue
        seen.add(lowered)
        deduped.append(normalized)
        if len(deduped) >= 20:
            break
    return deduped


def _is_http_url(url: str) -> bool:
    parsed = urlparse(url)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)
