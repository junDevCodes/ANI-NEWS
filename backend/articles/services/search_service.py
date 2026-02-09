import enum
import logging
import time
from typing import Any, Dict, Optional, Tuple

from django.conf import settings
from django.db.models import Q

logger = logging.getLogger("articles")


class CircuitState(enum.Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


class SearchService:
    """Elasticsearch 우선 검색 + PostgreSQL fallback 서비스."""

    _state = CircuitState.CLOSED
    _failure_count = 0
    _last_failure_time = 0.0
    _failure_threshold = 5
    _recovery_timeout = 60

    def __init__(self):
        self.es_url = getattr(settings, "ES_URL", "http://localhost:9200")
        self.es_index = getattr(settings, "ES_INDEX_NAME", "news")

    def search(self, query: str, page: int = 1, limit: int = 10, category: Optional[str] = None):
        page, limit = self._normalize_pagination(page, limit)
        category = self._normalize_category(category)

        if self._is_circuit_open():
            return self.search_postgresql_fallback(query, page, limit, category)

        try:
            rows, total = self.search_elasticsearch(query, page, limit, category)
            self._on_success()
            return rows, total
        except Exception:
            self._on_failure()
            logger.warning("Elasticsearch 검색 실패, fallback 수행", exc_info=True)
            return self.search_postgresql_fallback(query, page, limit, category)

    def search_elasticsearch(
        self,
        query: str,
        page: int = 1,
        limit: int = 10,
        category: Optional[str] = None,
    ) -> Tuple[list, int]:
        from elasticsearch import Elasticsearch

        es = Elasticsearch(
            self.es_url,
            request_timeout=3,
            max_retries=1,
            retry_on_timeout=False,
        )

        bool_query: Dict[str, Any] = {
            "must": [
                {
                    "multi_match": {
                        "query": query,
                        "fields": ["title^3", "content^1", "keywords^2", "writer^1"],
                        "type": "best_fields",
                        "fuzziness": "AUTO",
                    }
                }
            ],
            "filter": [],
        }
        if category and category != "전체":
            bool_query["filter"].append({"term": {"category": category}})

        result = es.search(
            index=self.es_index,
            query={"bool": bool_query},
            from_=(page - 1) * limit,
            size=limit,
            highlight={
                "fields": {
                    "title": {"pre_tags": ["<mark>"], "post_tags": ["</mark>"]},
                    "content": {
                        "pre_tags": ["<mark>"],
                        "post_tags": ["</mark>"],
                        "fragment_size": 200,
                        "number_of_fragments": 1,
                    },
                }
            },
        )

        hits = (result or {}).get("hits", {})
        rows = []
        for hit in hits.get("hits", []):
            source = dict(hit.get("_source") or {})
            highlight = hit.get("highlight") or {}
            source["title_highlight"] = (highlight.get("title") or [None])[0]
            source["content_highlight"] = (highlight.get("content") or [None])[0]
            source["search_score"] = float(hit.get("_score") or 0.0)
            source.setdefault("keywords", [])
            rows.append(source)

        return rows, self._extract_total_count(hits.get("total", 0))

    def search_postgresql_fallback(
        self,
        query: str,
        page: int = 1,
        limit: int = 10,
        category: Optional[str] = None,
    ) -> Tuple[list, int]:
        from django.apps import apps

        Article = apps.get_model("articles", "Article")
        queryset = Article.objects.filter(
            Q(title__icontains=query) | Q(content__icontains=query) | Q(writer__icontains=query),
            deleted_at__isnull=True,
        )

        if category and category != "전체":
            queryset = queryset.filter(category__code=category)

        total = queryset.count()
        rows = []
        offset = (page - 1) * limit
        for article in queryset.order_by("-write_date").prefetch_related("article_keywords__keyword")[offset : offset + limit]:
            rows.append(
                {
                    "id": article.id,
                    "title": article.title,
                    "writer": article.writer,
                    "write_date": article.write_date.isoformat() if article.write_date else None,
                    "category": article.category.code if article.category else "",
                    "content": (article.content or "")[:200],
                    "url": article.url,
                    "keywords": [ak.keyword.name for ak in article.article_keywords.all()],
                    "title_highlight": None,
                    "content_highlight": None,
                    "search_score": 0.0,
                }
            )

        return rows, total

    @classmethod
    def _normalize_pagination(cls, page: int, limit: int) -> Tuple[int, int]:
        safe_page = max(1, int(page or 1))
        safe_limit = max(1, min(int(limit or 10), 50))
        return safe_page, safe_limit

    @classmethod
    def _normalize_category(cls, category: Optional[str]) -> Optional[str]:
        if category is None:
            return None
        normalized = str(category).strip()
        if not normalized:
            return None
        return normalized[:50]

    @classmethod
    def _extract_total_count(cls, total: Any) -> int:
        if isinstance(total, int):
            return max(total, 0)
        if isinstance(total, dict):
            return max(int(total.get("value", 0) or 0), 0)
        return 0

    @classmethod
    def _is_circuit_open(cls):
        if cls._state == CircuitState.CLOSED:
            return False
        if cls._state == CircuitState.OPEN:
            if time.time() - cls._last_failure_time >= cls._recovery_timeout:
                cls._state = CircuitState.HALF_OPEN
                return False
            return True
        return False

    @classmethod
    def _on_success(cls):
        cls._state = CircuitState.CLOSED
        cls._failure_count = 0

    @classmethod
    def _on_failure(cls):
        cls._failure_count += 1
        cls._last_failure_time = time.time()
        if cls._failure_count >= cls._failure_threshold:
            cls._state = CircuitState.OPEN
        elif cls._state == CircuitState.HALF_OPEN:
            cls._state = CircuitState.OPEN
