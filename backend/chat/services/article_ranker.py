"""
기사 랭킹 서비스 (ArticleRanker)

하이브리드 검색 결과를 다요인 가중 합산으로 최종 랭킹한다.
- 관련성 (40%): RRF 스코어 정규화
- 최신성 (30%): 작성일 기반 시간 감쇠 (지수 함수)
- 다양성 (15%): 카테고리/출처 중복 시 감쇠
- 사용자 선호 (15%): 선호 카테고리/키워드 매칭 부스트
"""

import logging
import math
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List, Optional

from django.utils import timezone

from chat.services.hybrid_search import SearchResult

logger = logging.getLogger("chat")


# ============================================================
# 랭킹 결과 데이터 클래스
# ============================================================

@dataclass
class RankedArticle:
    """랭킹이 적용된 기사 — RAG 프롬프트 빌더에 전달"""
    article: SearchResult              # 원본 검색 결과
    rank: int                          # 최종 순위 (1부터 시작)
    final_score: float                 # 최종 가중 합산 스코어
    relevance_score: float = 0.0       # 관련성 스코어 (0~1)
    recency_score: float = 0.0         # 최신성 스코어 (0~1)
    diversity_score: float = 0.0       # 다양성 스코어 (0~1)
    preference_score: float = 0.0      # 선호 스코어 (0~1)


# ============================================================
# ArticleRanker 서비스
# ============================================================

class ArticleRanker:
    """다요인 기사 랭킹 서비스.

    가중 합산 공식:
        final = relevance * 0.4 + recency * 0.3 + diversity * 0.15 + preference * 0.15

    각 요인은 0~1 범위로 정규화된다.
    """

    # ---- 가중치 상수 ----
    WEIGHT_RELEVANCE = 0.40
    WEIGHT_RECENCY = 0.30
    WEIGHT_DIVERSITY = 0.15
    WEIGHT_PREFERENCE = 0.15

    # ---- 시간 감쇠 파라미터 ----
    RECENCY_HALF_LIFE_DAYS = 7  # 7일 경과 시 최신성 스코어 0.5

    # ---- 다양성 감쇠 파라미터 ----
    DIVERSITY_CATEGORY_DECAY = 0.15  # 같은 카테고리 반복 시 감쇠율
    DIVERSITY_SOURCE_DECAY = 0.10    # 같은 출처 반복 시 추가 감쇠율

    def rank(
        self,
        search_results: List[SearchResult],
        top_n: int = 5,
        user_preferences: Optional[Dict] = None,
    ) -> List[RankedArticle]:
        """검색 결과를 다요인 랭킹한다.

        Args:
            search_results: HybridSearchService의 검색 결과
            top_n: 반환할 상위 기사 수
            user_preferences: {"categories": [...], "keywords": [...]}

        Returns:
            최종 스코어 내림차순 RankedArticle 리스트
        """
        if not search_results:
            return []

        # 각 요인별 스코어 계산
        relevance = self._calculate_relevance_scores(search_results)
        recency = self._calculate_recency_scores(search_results)
        diversity = self._calculate_diversity_scores(search_results)
        preference = self._calculate_preference_scores(search_results, user_preferences)

        # 가중 합산
        ranked = []
        for result in search_results:
            doc_id = result.id
            final = (
                relevance.get(doc_id, 0.0) * self.WEIGHT_RELEVANCE
                + recency.get(doc_id, 0.0) * self.WEIGHT_RECENCY
                + diversity.get(doc_id, 0.0) * self.WEIGHT_DIVERSITY
                + preference.get(doc_id, 0.0) * self.WEIGHT_PREFERENCE
            )

            ranked.append(RankedArticle(
                article=result,
                rank=0,  # 정렬 후 설정
                final_score=final,
                relevance_score=relevance.get(doc_id, 0.0),
                recency_score=recency.get(doc_id, 0.0),
                diversity_score=diversity.get(doc_id, 0.0),
                preference_score=preference.get(doc_id, 0.0),
            ))

        # 최종 스코어 내림차순 정렬
        ranked.sort(key=lambda r: r.final_score, reverse=True)

        # 상위 N개 선택 및 순위 부여
        top = ranked[:top_n]
        for i, item in enumerate(top, start=1):
            item.rank = i

        return top

    # ============================================================
    # 관련성 스코어 (40%)
    # ============================================================

    def _calculate_relevance_scores(
        self, results: List[SearchResult]
    ) -> Dict[str, float]:
        """RRF 스코어를 0~1로 정규화한다 (최고점 = 1.0)"""
        if not results:
            return {}

        max_rrf = max(r.rrf_score for r in results)
        if max_rrf <= 0:
            return {r.id: 1.0 for r in results}

        return {
            r.id: r.rrf_score / max_rrf
            for r in results
        }

    # ============================================================
    # 최신성 스코어 (30%)
    # ============================================================

    def _calculate_recency_scores(
        self, results: List[SearchResult]
    ) -> Dict[str, float]:
        """작성일 기반 시간 감쇠 스코어를 계산한다.

        지수 감쇠: score = exp(-lambda * days)
        lambda = ln(2) / half_life_days
        """
        now = timezone.now()
        decay_lambda = math.log(2) / self.RECENCY_HALF_LIFE_DAYS

        scores = {}
        for r in results:
            days_ago = self._days_since(r.write_date, now)
            if days_ago is None:
                # 날짜 파싱 실패 → 기본값
                scores[r.id] = 0.5
            else:
                scores[r.id] = math.exp(-decay_lambda * days_ago)

        return scores

    @staticmethod
    def _days_since(date_str: str, now: datetime) -> Optional[float]:
        """날짜 문자열과 현재 시각의 차이를 일 단위로 계산"""
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
            try:
                dt = datetime.strptime(date_str, fmt)
                # timezone-aware로 변환
                if timezone.is_naive(dt):
                    dt = timezone.make_aware(dt)
                delta = now - dt
                return max(delta.total_seconds() / 86400, 0.0)
            except (ValueError, TypeError):
                continue
        return None

    # ============================================================
    # 다양성 스코어 (15%)
    # ============================================================

    def _calculate_diversity_scores(
        self, results: List[SearchResult]
    ) -> Dict[str, float]:
        """카테고리/출처 중복 시 감쇠하는 다양성 스코어를 계산한다.

        첫 등장 = 1.0, 같은 카테고리 반복마다 CATEGORY_DECAY씩 감소,
        같은 출처까지 반복이면 SOURCE_DECAY 추가 감소.
        """
        scores = {}
        category_count: Dict[str, int] = {}
        source_count: Dict[str, int] = {}

        for r in results:
            cat = r.category or "unknown"
            src = r.source or "unknown"

            cat_seen = category_count.get(cat, 0)
            src_seen = source_count.get(src, 0)

            # 다양성 스코어: 기본 1.0에서 감쇠
            score = 1.0
            score -= cat_seen * self.DIVERSITY_CATEGORY_DECAY
            score -= src_seen * self.DIVERSITY_SOURCE_DECAY
            scores[r.id] = max(score, 0.1)  # 최소 0.1 보장

            category_count[cat] = cat_seen + 1
            source_count[src] = src_seen + 1

        return scores

    # ============================================================
    # 사용자 선호 스코어 (15%)
    # ============================================================

    def _calculate_preference_scores(
        self,
        results: List[SearchResult],
        user_preferences: Optional[Dict],
    ) -> Dict[str, float]:
        """사용자 선호 카테고리/키워드 매칭 부스트.

        Args:
            user_preferences: {"categories": [...], "keywords": [...]}
        """
        base_score = 0.5  # 선호 정보 없을 때 기본값

        if not user_preferences:
            return {r.id: base_score for r in results}

        pref_categories = set(user_preferences.get("categories") or [])
        pref_keywords = set(user_preferences.get("keywords") or [])

        if not pref_categories and not pref_keywords:
            return {r.id: base_score for r in results}

        scores = {}
        for r in results:
            score = base_score

            # 선호 카테고리 매칭 (+0.3)
            if r.category in pref_categories:
                score += 0.3

            # 선호 키워드 매칭 (키워드당 +0.1, 최대 +0.2)
            keyword_boost = 0.0
            for kw in r.keywords:
                if kw in pref_keywords:
                    keyword_boost += 0.1
            score += min(keyword_boost, 0.2)

            scores[r.id] = min(score, 1.0)

        return scores
