"""
개인화 탐색 피드 서비스

UserCategoryWeight 사전집계 데이터를 활용하여
사용자 관심 카테고리 가중치 기반 개인화 피드를 제공한다.

비인증 사용자는 콜드스타트(인기순) 피드를 반환한다.
"""

import logging
from typing import List, Optional, Tuple

from django.apps import apps
from django.db.models import Case, FloatField, Value, When

logger = logging.getLogger("articles")


class PersonalizedFeedService:
    """3-signal 기반 개인화 피드 서비스

    Args:
        user: 인증된 사용자 객체 (None이면 콜드스타트)
    """

    def __init__(self, user=None):
        self.user = user
        self.Article = apps.get_model("articles", "Article")

    def get_feed(
        self,
        tab: str = "recommended",
        category: str = "",
        page: int = 1,
        page_size: int = 12,
    ) -> Tuple[list, int]:
        """탭별 개인화 피드를 반환한다.

        Args:
            tab: 피드 탭 (recommended|top|tech)
            category: 카테고리 코드 필터
            page: 페이지 번호
            page_size: 페이지당 기사 수

        Returns:
            (기사 리스트, 전체 개수)
        """
        if tab == "top":
            return self._get_popular_feed(category, page, page_size)
        elif tab == "tech":
            return self._get_tech_feed(category, page, page_size)
        else:
            return self._get_recommended_feed(category, page, page_size)

    def _get_base_queryset(self):
        """소프트 삭제 제외, 관계 프리로드된 기본 쿼리셋"""
        return self.Article._base_queryset()

    def _get_recommended_feed(
        self, category: str, page: int, page_size: int,
    ) -> Tuple[list, int]:
        """카테고리 가중치 기반 추천 피드"""
        queryset = self._get_base_queryset()
        if category:
            queryset = queryset.filter(category__code=category)

        # 인증 사용자: 카테고리 가중치 기반 정렬
        if self.user and self.user.is_authenticated:
            queryset = self._apply_category_weight_ordering(queryset)
        else:
            # 콜드스타트: 최신순
            queryset = queryset.order_by("-write_date")

        total_count = queryset.count()
        offset = (page - 1) * page_size
        return list(queryset[offset: offset + page_size]), total_count

    def _get_popular_feed(
        self, category: str, page: int, page_size: int,
    ) -> Tuple[list, int]:
        """인기순 피드"""
        return self.Article.get_article_list(
            category=category, page=page, limit=page_size, sort_by="popular",
        )

    def _get_tech_feed(
        self, category: str, page: int, page_size: int,
    ) -> Tuple[list, int]:
        """IT/과학 카테고리 피드"""
        cat_filter = category or "IT_과학"
        return self.Article.get_article_list(
            category=cat_filter, page=page, limit=page_size, sort_by="latest",
        )

    def _apply_category_weight_ordering(self, queryset):
        """UserCategoryWeight 기반 카테고리 우선순위 정렬"""
        try:
            UserCategoryWeight = apps.get_model("dashboard", "UserCategoryWeight")
        except LookupError:
            return queryset.order_by("-write_date")

        weights = UserCategoryWeight.objects.filter(
            user=self.user,
        ).values_list("category_id", "weight")

        if not weights:
            return queryset.order_by("-write_date")

        # 카테고리별 가중치 When 조건 생성
        whens = [
            When(category_id=cat_id, then=Value(float(weight)))
            for cat_id, weight in weights
        ]

        return queryset.annotate(
            personal_score=Case(
                *whens,
                default=Value(0.0),
                output_field=FloatField(),
            ),
        ).order_by("-personal_score", "-write_date")
