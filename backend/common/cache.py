"""
캐싱 유틸리티 모듈

Django cache framework를 활용한 캐싱 헬퍼 함수를 제공합니다.
Redis 미사용 환경에서도 graceful fallback으로 정상 동작합니다.

무효화 전략: 버전 키(version key) 방식
- 각 도메인(articles, market)마다 버전 카운터를 관리
- 캐시 키에 버전을 포함하여 생성
- 무효화 시 버전만 증가 → 이전 키는 자연 만료 (O(1) 무효화)
"""

import hashlib
import logging
import re

from django.core.cache import cache

logger = logging.getLogger("common")

# ============================================================
# 캐시 키 상수
# ============================================================

CACHE_KEY_PREFIX = "ani"

# TTL (초 단위)
TTL_ARTICLE_LIST = 60 * 5       # 기사 목록: 5분
TTL_MARKET_INDICES = 60 * 10    # 시장 지수: 10분
TTL_TRENDING_STOCKS = 60 * 10   # 트렌딩 종목: 10분
TTL_CATEGORIES = 60 * 60        # 카테고리: 1시간
TTL_RECOMMENDATION = 60 * 30    # 추천: 30분
TTL_ANALYTICS = 60 * 15         # 분석 통계: 15분
TTL_EXPLORE_FEED = 60 * 3        # 탐색 피드: 3분 (캐시 적중률 우선)

# 버전 키 TTL (24시간) — 모든 데이터 TTL보다 충분히 길어야 함
_VERSION_TTL = 60 * 60 * 24

_SAFE_KEY_PART_PATTERN = re.compile(r"^[A-Za-z0-9._-]+$")
_MAX_KEY_PART_LEN = 48
_MAX_CACHE_KEY_LEN = 180


# ============================================================
# 버전 키 관리 (무효화 전략 핵심)
# ============================================================

def _version_key(domain: str) -> str:
    """버전 카운터의 캐시 키를 반환한다."""
    return f"{CACHE_KEY_PREFIX}:v:{domain}"


def _get_version(domain: str) -> int:
    """캐시 도메인의 현재 버전을 조회한다."""
    try:
        version = cache.get(_version_key(domain))
        return int(version) if version is not None else 0
    except Exception:
        return 0


def _bump_version(domain: str) -> int:
    """캐시 도메인의 버전을 증가시킨다. (무효화)

    기존 캐시 키들은 이전 버전이 포함되어 있어
    새 버전 키로 조회 시 자연스럽게 cache miss가 발생한다.
    """
    key = _version_key(domain)
    try:
        try:
            new_version = cache.incr(key)
        except ValueError:
            # 키가 존재하지 않으면 1로 초기화
            cache.set(key, 1, _VERSION_TTL)
            new_version = 1
        return new_version
    except Exception:
        logger.debug("캐시 버전 증가 실패 (domain=%s)", domain)
        return 0


# ============================================================
# 캐시 키 생성 함수
# ============================================================

def _hash_key_part(value) -> str:
    text = str(value)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:24]


def _normalize_key_part(value) -> str:
    text = str(value)
    if not text:
        return "empty"
    if len(text) <= _MAX_KEY_PART_LEN and _SAFE_KEY_PART_PATTERN.fullmatch(text):
        return text
    return f"h{_hash_key_part(text)}"


def _make_key(*parts):
    """캐시 키를 생성합니다."""
    normalized_parts = [_normalize_key_part(part) for part in parts]
    key = ":".join([CACHE_KEY_PREFIX] + normalized_parts)
    if len(key) <= _MAX_CACHE_KEY_LEN:
        return key
    digest = _hash_key_part(key)
    return f"{CACHE_KEY_PREFIX}:hashed:{digest}"


def article_list_key(category: str, sort_by: str, page: int, page_size: int) -> str:
    """기사 목록 캐시 키 (버전 포함)"""
    v = _get_version("articles")
    return _make_key("articles", f"v{v}", category, sort_by, page, page_size)


def market_indices_key() -> str:
    """시장 지수 캐시 키 (버전 포함)"""
    v = _get_version("market")
    return _make_key("market", f"v{v}", "indices")


def trending_stocks_key(limit: int) -> str:
    """트렌딩 종목 캐시 키 (버전 포함)"""
    v = _get_version("market")
    return _make_key("market", f"v{v}", "trending", limit)


def categories_key() -> str:
    """카테고리 목록 캐시 키"""
    return _make_key("categories")


def recommendation_key(user_id: int, algorithm: str, category: str, page: int) -> str:
    """추천 결과 캐시 키"""
    return _make_key("recommend", user_id, algorithm, category, page)


def analytics_overview_key(user_id: int) -> str:
    """분석 개요 캐시 키 (버전 포함)"""
    v = _get_version("analytics")
    return _make_key("analytics", f"v{v}", "overview", user_id)


def explore_feed_key(user_id: int, tab: str, category: str, page: int, page_size: int) -> str:
    """탐색 피드 캐시 키 (버전 포함)"""
    v = _get_version("explore")
    return _make_key("explore", f"v{v}", user_id, tab, category, page, page_size)


# ============================================================
# 캐시 조회/저장 헬퍼
# ============================================================

def cache_get(key: str):
    """
    캐시에서 데이터를 조회합니다.
    Redis 연결 실패 시 None을 반환합니다.
    """
    try:
        return cache.get(key)
    except Exception:
        logger.debug("캐시 조회 실패 (key=%s)", key)
        return None


def cache_set(key: str, value, ttl: int):
    """
    캐시에 데이터를 저장합니다.
    Redis 연결 실패 시 조용히 넘어갑니다.
    """
    try:
        cache.set(key, value, ttl)
    except Exception:
        logger.debug("캐시 저장 실패 (key=%s)", key)


def cache_delete(key: str):
    """
    캐시에서 특정 키를 삭제합니다.
    Redis 연결 실패 시 조용히 넘어갑니다.
    """
    try:
        cache.delete(key)
    except Exception:
        logger.debug("캐시 삭제 실패 (key=%s)", key)


def cache_delete_pattern(pattern: str):
    """
    패턴에 매칭되는 캐시 키를 모두 삭제합니다.
    Django 기본 cache는 패턴 삭제를 지원하지 않으므로
    알려진 키들을 명시적으로 삭제합니다.
    """
    try:
        # Django 기본 cache backend는 delete_pattern 미지원
        # 대신 알려진 키 접두사로 개별 삭제
        if hasattr(cache, 'delete_pattern'):
            cache.delete_pattern(pattern)
        else:
            logger.debug("캐시 백엔드가 패턴 삭제를 지원하지 않습니다: %s", pattern)
    except Exception:
        logger.debug("캐시 패턴 삭제 실패 (pattern=%s)", pattern)


# ============================================================
# 기사 캐시 무효화
# ============================================================

def invalidate_article_caches():
    """
    기사 관련 캐시를 버전 증가로 무효화합니다.

    버전 키 전략: 도메인 버전을 증가시켜 이전 버전의 캐시 키가
    자연 만료되도록 합니다. O(1) 연산으로 모든 기사 캐시를 무효화합니다.
    """
    new_version = _bump_version("articles")
    logger.debug("기사 캐시 무효화 완료 (version=%d)", new_version)


def invalidate_market_caches():
    """
    시장 관련 캐시를 버전 증가로 무효화합니다.

    버전 키 전략: 도메인 버전을 증가시켜 이전 버전의 캐시 키가
    자연 만료되도록 합니다.
    """
    new_version = _bump_version("market")
    logger.debug("시장 캐시 무효화 완료 (version=%d)", new_version)


def invalidate_admin_stats_caches():
    """
    관리자 통계 캐시를 버전 증가로 무효화합니다.

    aggregate_stats 커맨드 실행 후 호출하여 관리자 대시보드 캐시를
    갱신합니다. 또한 직접 키 삭제도 수행합니다.
    """
    new_version = _bump_version("admin_stats")
    logger.debug("관리자 통계 캐시 무효화 완료 (version=%d)", new_version)
    # 직접 키 삭제 (TTL 내 잔존 방지)
    for key in [
        "ani:admin:overview",
        "ani:admin:system",
    ]:
        cache_delete(key)


def invalidate_analytics_caches():
    """
    분석 통계 캐시를 버전 증가로 무효화합니다.

    버전 키 전략: 도메인 버전을 증가시켜 이전 버전의 캐시 키가
    자연 만료되도록 합니다.
    """
    new_version = _bump_version("analytics")
    logger.debug("분석 캐시 무효화 완료 (version=%d)", new_version)


def invalidate_explore_caches():
    """
    탐색 피드 캐시를 버전 증가로 무효화합니다.

    사용자 인터랙션(기사 읽기, 읽기 시간 기록) 발생 시 호출하여
    개인화 가중치가 즉시 반영되도록 합니다.
    """
    new_version = _bump_version("explore")
    logger.debug("탐색 피드 캐시 무효화 완료 (version=%d)", new_version)
