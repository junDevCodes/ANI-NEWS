"""
캐싱 유틸리티 모듈

Django cache framework를 활용한 캐싱 헬퍼 함수를 제공합니다.
Redis 미사용 환경에서도 graceful fallback으로 정상 동작합니다.
"""

import hashlib
import logging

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


# ============================================================
# 캐시 키 생성 함수
# ============================================================

def _make_key(*parts):
    """캐시 키를 생성합니다."""
    return ":".join([CACHE_KEY_PREFIX] + [str(p) for p in parts])


def article_list_key(category: str, sort_by: str, page: int, page_size: int) -> str:
    """기사 목록 캐시 키"""
    return _make_key("articles", category, sort_by, page, page_size)


def market_indices_key() -> str:
    """시장 지수 캐시 키"""
    return _make_key("market", "indices")


def trending_stocks_key(limit: int) -> str:
    """트렌딩 종목 캐시 키"""
    return _make_key("market", "trending", limit)


def categories_key() -> str:
    """카테고리 목록 캐시 키"""
    return _make_key("categories")


def recommendation_key(user_id: int, algorithm: str, category: str, page: int) -> str:
    """추천 결과 캐시 키"""
    return _make_key("recommend", user_id, algorithm, category, page)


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
    기사 관련 캐시를 모두 무효화합니다.
    기사 생성/수정/좋아요 시 호출합니다.
    """
    # 자주 사용되는 기사 목록 캐시를 삭제
    common_sorts = ["latest", "popular"]
    common_categories = ["전체", "economy", "IT_science", "politics", "society"]
    common_pages = [1, 2, 3]
    common_sizes = [10, 20]

    for cat in common_categories:
        for sort_by in common_sorts:
            for page in common_pages:
                for size in common_sizes:
                    key = article_list_key(cat, sort_by, page, size)
                    cache_delete(key)

    logger.debug("기사 캐시 무효화 완료")


def invalidate_market_caches():
    """시장 관련 캐시를 무효화합니다."""
    cache_delete(market_indices_key())
    for limit in [5, 10, 20, 50]:
        cache_delete(trending_stocks_key(limit))
    logger.debug("시장 캐시 무효화 완료")
