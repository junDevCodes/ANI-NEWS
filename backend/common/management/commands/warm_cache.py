"""캐시 워밍 커맨드

자주 조회되는 데이터를 미리 캐시에 로드하여
첫 요청의 응답 속도를 개선합니다.

사용법:
    python manage.py warm_cache              # 전체 캐시 워밍
    python manage.py warm_cache --dry-run    # 실행 없이 계획만 표시
    python manage.py warm_cache --only articles  # 기사만 워밍
"""

import logging

from django.apps import apps
from django.core.management.base import BaseCommand

from common.cache import (
    TTL_ARTICLE_LIST,
    TTL_CATEGORIES,
    TTL_MARKET_INDICES,
    TTL_TRENDING_STOCKS,
    article_list_key,
    cache_set,
    categories_key,
    market_indices_key,
    trending_stocks_key,
)

logger = logging.getLogger("common")


class Command(BaseCommand):
    help = "자주 조회되는 데이터를 캐시에 미리 로드합니다"

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run", action="store_true",
            help="실제 캐싱 없이 계획만 표시합니다",
        )
        parser.add_argument(
            "--only", type=str, default="",
            help="특정 대상만 워밍 (articles, market, categories)",
        )

    def handle(self, *args, **options):
        dry_run = options["dry_run"]
        only = options["only"]

        targets = {
            "categories": self._warm_categories,
            "articles": self._warm_articles,
            "market": self._warm_market,
        }

        if only:
            targets = {k: v for k, v in targets.items() if k == only}

        if dry_run:
            self.stdout.write(self.style.WARNING("=== DRY RUN 모드 ==="))

        total = 0
        for name, warm_fn in targets.items():
            try:
                count = warm_fn(dry_run)
                total += count
                self.stdout.write(f"  {name}: {count}건 캐싱")
            except Exception as e:
                self.stdout.write(
                    self.style.WARNING(f"  {name}: 워밍 실패 ({e})")
                )

        self.stdout.write(self.style.SUCCESS(f"캐시 워밍 완료: 총 {total}건"))

    def _warm_categories(self, dry_run: bool) -> int:
        """카테고리 목록 캐시 워밍"""
        try:
            Category = apps.get_model("articles", "Category")
        except LookupError:
            return 0

        categories = list(
            Category.objects.values_list("code", "name").order_by("display_order")
        )
        if not dry_run and categories:
            cache_set(categories_key(), categories, TTL_CATEGORIES)
        return 1 if categories else 0

    def _warm_articles(self, dry_run: bool) -> int:
        """기사 목록 캐시 워밍 (카테고리별 첫 페이지)"""
        try:
            Article = apps.get_model("articles", "Article")
            Category = apps.get_model("articles", "Category")
        except LookupError:
            return 0

        # 카테고리 코드 수집 (빈 문자열 = 전체 조회)
        category_codes = [""] + list(
            Category.objects.values_list("code", flat=True)
        )
        count = 0

        page_size = 10
        for cat_code in category_codes:
            for sort_by in ["latest", "popular"]:
                try:
                    articles, total_count = Article.get_article_list(
                        category=cat_code, page=1, limit=page_size, sort_by=sort_by,
                    )
                    if not dry_run:
                        # ArticleListView와 동일한 포맷으로 캐싱
                        # (뷰는 {"data": serializer.data, "pagination": {...}} 형태를 기대)
                        from articles.serializers import ArticleListSerializer

                        serializer = ArticleListSerializer(articles, many=True, context={})
                        total_pages = (total_count + page_size - 1) // page_size if total_count else 0
                        pagination = {
                            "type": "offset",
                            "current_page": 1,
                            "per_page": page_size,
                            "total_pages": total_pages,
                            "total_count": total_count,
                        }
                        key = article_list_key(cat_code, sort_by, 1, page_size)
                        cache_set(key, {"data": serializer.data, "pagination": pagination}, TTL_ARTICLE_LIST)
                    count += 1
                except Exception:
                    pass

        return count

    def _warm_market(self, dry_run: bool) -> int:
        """시장 데이터 캐시 워밍"""
        count = 0

        # 시장 지수
        try:
            MarketIndex = apps.get_model("market", "MarketIndex")
            indices = list(
                MarketIndex.objects.filter(is_active=True).order_by("display_order").values(
                    "name", "value", "change", "change_percent", "updated_at",
                )
            )
            if not dry_run and indices:
                cache_set(market_indices_key(), indices, TTL_MARKET_INDICES)
            count += 1
        except LookupError:
            pass

        # 트렌딩 종목
        try:
            Stock = apps.get_model("market", "Stock")
            stocks = list(
                Stock.objects.filter(is_active=True).values(
                    "id", "symbol", "name", "market",
                )[:10]
            )
            if not dry_run and stocks:
                cache_set(trending_stocks_key(10), stocks, TTL_TRENDING_STOCKS)
            count += 1
        except LookupError:
            pass

        return count
