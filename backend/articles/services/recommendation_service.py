"""
기사 추천 서비스 모듈

4가지 추천 알고리즘을 구현합니다:
- cosine: 코사인 유사도 기반 (좋아요 기사 임베딩 평균)
- keyword: 키워드 빈도 매칭
- category: 카테고리 선호도 기반
- hybrid: 가중 복합 추천 (cosine + keyword)
"""

import logging
import random
from typing import List, Optional

from django.db.models import Avg, Case, Count, IntegerField, Q, When

logger = logging.getLogger('articles')


class RecommendationService:
    """
    기사 추천 서비스

    사용자의 좋아요 이력을 기반으로 4가지 알고리즘을 통해
    개인화된 기사를 추천합니다.
    """

    def __init__(self):
        from django.apps import apps
        self.Article = apps.get_model('articles', 'Article')
        self.UserArticleInteraction = apps.get_model(
            'articles', 'UserArticleInteraction'
        )

    # ============================================================
    # 공개 메서드
    # ============================================================

    def get_recommendations(
        self,
        user_id: int,
        category: str = '전체',
        page: int = 1,
        limit: int = 10,
        algorithm: str = 'cosine',
    ) -> tuple:
        """
        추천 기사 목록 조회

        사용자의 상호작용 이력이 없으면 최신순으로 반환합니다.

        Args:
            user_id: 사용자 ID
            category: 카테고리 필터
            page: 페이지 번호
            limit: 페이지 크기
            algorithm: 추천 알고리즘 (cosine/keyword/category/hybrid)

        Returns:
            tuple: (추천 기사 리스트, 전체 개수)
        """
        # 모델에 get_recommendation_article_list가 있으면 사용
        if hasattr(self.Article, 'get_recommendation_article_list'):
            # hybrid는 별도 처리
            if algorithm == 'hybrid':
                return self._recommend_hybrid(
                    user_id, category, page, limit
                )

            try:
                return self.Article.get_recommendation_article_list(
                    user_id=user_id,
                    category=category,
                    page=page,
                    limit=limit,
                    algorithm=algorithm,
                )
            except Exception as e:
                logger.error(f"추천 조회 오류 (algorithm={algorithm}): {e}")
                return self._fallback_latest(category, page, limit)

        # 모델 메서드가 없으면 직접 구현
        algorithm_map = {
            'cosine': self._recommend_cosine,
            'keyword': self._recommend_keyword,
            'category': self._recommend_category,
            'hybrid': self._recommend_hybrid,
        }

        recommend_func = algorithm_map.get(algorithm, self._recommend_cosine)

        try:
            return recommend_func(user_id, category, page, limit)
        except Exception as e:
            logger.error(f"추천 알고리즘 실행 오류: {e}")
            return self._fallback_latest(category, page, limit)

    # ============================================================
    # 코사인 유사도 기반 추천
    # ============================================================

    def _recommend_cosine(
        self,
        user_id: int,
        category: str,
        page: int,
        limit: int,
    ) -> tuple:
        """
        코사인 유사도 기반 추천

        사용자가 좋아요한 기사들의 평균 임베딩 벡터를 계산하고,
        pgvector의 CosineDistance로 유사한 기사를 정렬합니다.
        """
        offset = (page - 1) * limit

        # 사용자 상호작용 조회
        user_interactions = self.UserArticleInteraction.objects.filter(
            user_id=user_id
        )
        if not user_interactions.exists():
            return self._fallback_latest(category, page, limit)

        # 좋아요한 기사 ID 목록
        liked_ids = self.UserArticleInteraction.objects.filter(
            user_id=user_id, interaction_type='like'
        ).values_list('article_id', flat=True)

        # 기본 쿼리셋 (좋아요한 기사 제외)
        queryset = self._get_base_queryset(category, liked_ids)
        total_count = queryset.count()

        # 좋아요 기사 평균 임베딩 계산
        avg_embedding = (
            user_interactions.filter(interaction_type='like')
            .aggregate(Avg('article__embedding'))
            .get('article__embedding__avg')
        )

        if avg_embedding is None:
            articles = list(
                queryset.order_by('-write_date')[offset:offset + limit]
            )
        else:
            try:
                from pgvector.django import CosineDistance
                articles = list(
                    queryset.order_by(
                        CosineDistance('embedding', avg_embedding)
                    )[offset:offset + limit]
                )
            except ImportError:
                logger.warning("pgvector를 사용할 수 없어 최신순으로 대체합니다.")
                articles = list(
                    queryset.order_by('-write_date')[offset:offset + limit]
                )

        # 결과를 랜덤하게 섞기 (다양성 확보)
        random.shuffle(articles)

        return articles, total_count

    # ============================================================
    # 키워드 매칭 기반 추천
    # ============================================================

    def _recommend_keyword(
        self,
        user_id: int,
        category: str,
        page: int,
        limit: int,
    ) -> tuple:
        """
        키워드 빈도 매칭 기반 추천

        사용자가 좋아요한 기사들의 키워드 빈도를 분석하고,
        해당 키워드가 많이 포함된 기사를 우선 추천합니다.
        """
        offset = (page - 1) * limit

        # 좋아요한 기사 ID 목록
        liked_ids = self.UserArticleInteraction.objects.filter(
            user_id=user_id, interaction_type='like'
        ).values_list('article_id', flat=True)

        if not liked_ids:
            return self._fallback_latest(category, page, limit)

        # 기본 쿼리셋
        queryset = self._get_base_queryset(category, liked_ids)
        total_count = queryset.count()

        # 좋아요 기사의 키워드 빈도 수집
        liked_articles = self.Article.objects.filter(
            id__in=liked_ids
        ).prefetch_related('article_keywords__keyword')
        keyword_counts = {}
        for article in liked_articles:
            for ak in article.article_keywords.all():
                kw = ak.keyword.name
                keyword_counts[kw] = keyword_counts.get(kw, 0) + 1

        if not keyword_counts:
            articles = list(
                queryset.order_by('-write_date')[offset:offset + limit]
            )
        else:
            # 상위 키워드 기반 기사 필터링 (DB 레벨)
            top_keywords = sorted(
                keyword_counts, key=keyword_counts.get, reverse=True
            )[:10]
            articles = list(
                queryset.filter(
                    article_keywords__keyword__name__in=top_keywords
                ).distinct().order_by('-write_date')[offset:offset + limit]
            )

        random.shuffle(articles)
        return articles, total_count

    # ============================================================
    # 카테고리 선호도 기반 추천
    # ============================================================

    def _recommend_category(
        self,
        user_id: int,
        category: str,
        page: int,
        limit: int,
    ) -> tuple:
        """
        카테고리 선호도 기반 추천

        사용자의 카테고리별 좋아요 통계를 분석하고,
        선호 카테고리 기사를 우선 추천합니다.
        """
        offset = (page - 1) * limit

        # 좋아요한 기사 ID 목록
        liked_ids = self.UserArticleInteraction.objects.filter(
            user_id=user_id, interaction_type='like'
        ).values_list('article_id', flat=True)

        if not liked_ids:
            return self._fallback_latest(category, page, limit)

        # 기본 쿼리셋
        queryset = self._get_base_queryset(category, liked_ids)
        total_count = queryset.count()

        # 카테고리별 좋아요 통계
        category_counts = (
            self.Article.objects.filter(id__in=liked_ids)
            .values('category')
            .annotate(count=Count('category'))
            .order_by('-count')
        )

        if category_counts:
            # 선호 카테고리 순서로 정렬
            preferred_categories = [
                item['category'] for item in category_counts
            ]
            articles = list(
                queryset.annotate(
                    category_priority=Case(
                        *[
                            When(category=cat, then=pos)
                            for pos, cat in enumerate(preferred_categories)
                        ],
                        default=len(preferred_categories),
                        output_field=IntegerField(),
                    )
                ).order_by('category_priority', '-write_date')[
                    offset:offset + limit
                ]
            )
        else:
            articles = list(
                queryset.order_by('-write_date')[offset:offset + limit]
            )

        random.shuffle(articles)
        return articles, total_count

    # ============================================================
    # 하이브리드 추천
    # ============================================================

    def _recommend_hybrid(
        self,
        user_id: int,
        category: str,
        page: int,
        limit: int,
    ) -> tuple:
        """
        가중 복합 추천

        코사인 유사도 (70%)와 키워드 매칭 (30%)을 결합합니다.
        요청된 페이지를 정확히 커버하기 위해 충분한 범위의 후보를 가져옵니다.
        """
        # 요청된 페이지까지 커버할 수 있는 후보 수 (page * limit의 3배)
        fetch_size = max(page * limit * 3, limit * 3)

        # 코사인 추천 결과 (더 넓은 범위로 가져옴)
        cosine_articles, total_count = self._recommend_cosine(
            user_id, category, 1, fetch_size
        )

        # 키워드 추천 결과
        keyword_articles, _ = self._recommend_keyword(
            user_id, category, 1, fetch_size
        )

        # 가중 스코어 계산
        article_scores = {}
        cosine_weight = 0.7
        keyword_weight = 0.3

        # 코사인 점수 (순위 기반)
        for rank, article in enumerate(cosine_articles):
            score = cosine_weight * (1.0 / (rank + 1))
            article_scores[article.id] = {
                'article': article,
                'score': score,
            }

        # 키워드 점수 (순위 기반)
        for rank, article in enumerate(keyword_articles):
            score = keyword_weight * (1.0 / (rank + 1))
            if article.id in article_scores:
                article_scores[article.id]['score'] += score
            else:
                article_scores[article.id] = {
                    'article': article,
                    'score': score,
                }

        # 점수 내림차순 정렬
        sorted_articles = sorted(
            article_scores.values(),
            key=lambda x: x['score'],
            reverse=True,
        )

        # 페이징
        offset = (page - 1) * limit
        result = [
            item['article']
            for item in sorted_articles[offset:offset + limit]
        ]

        return result, total_count

    # ============================================================
    # 유틸리티 메서드
    # ============================================================

    def _get_base_queryset(self, category: str, exclude_ids=None):
        """카테고리 필터와 제외 ID를 적용한 기본 쿼리셋 생성"""
        queryset = self.Article.objects.all()

        # soft delete 필터
        if hasattr(self.Article, 'deleted_at'):
            queryset = queryset.filter(deleted_at__isnull=True)

        # 카테고리 필터 (FK 기반)
        if category and category != '전체':
            queryset = queryset.filter(category__code=category)

        # 이미 좋아요한 기사 제외
        if exclude_ids is not None:
            queryset = queryset.exclude(id__in=exclude_ids)

        return queryset

    def _fallback_latest(
        self,
        category: str,
        page: int,
        limit: int,
    ) -> tuple:
        """상호작용 이력이 없을 때 최신순 폴백"""
        queryset = self._get_base_queryset(category)
        total_count = queryset.count()
        offset = (page - 1) * limit
        articles = list(
            queryset.order_by('-write_date')[offset:offset + limit]
        )
        return articles, total_count
