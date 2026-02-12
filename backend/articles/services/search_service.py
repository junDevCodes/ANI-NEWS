import enum
import logging
import threading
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
    _lock = threading.Lock()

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
        if category:
            # ES 인덱스에는 category_id(정수)와 category_name(문자열)만 존재
            # 프론트엔드에서 category CODE를 전송하므로, DB에서 ID로 변환하여 필터링
            category_id = self._resolve_category_id(category)
            if category_id is not None:
                bool_query["filter"].append({"term": {"category_id": category_id}})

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
            # ES 문서 필드명 정규화: 구 형식 호환
            if "category_name" not in source and "category" in source:
                source["category_name"] = source.pop("category")
            # category_code가 없으면 category_name에서 복사 (하위 호환)
            source.setdefault("category_code", "")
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

        if category:
            # 숫자 ID 또는 카테고리 코드 모두 대응
            try:
                cat_id = int(category)
                queryset = queryset.filter(category_id=cat_id)
            except (TypeError, ValueError):
                queryset = queryset.filter(category__code=category)

        total = queryset.count()
        rows = []
        offset = (page - 1) * limit
        for article in queryset.order_by("-write_date").select_related("category", "source").prefetch_related("article_keywords__keyword")[offset : offset + limit]:
            rows.append(
                {
                    "id": article.id,
                    "title": article.title,
                    "writer": article.writer,
                    "write_date": article.write_date.isoformat() if article.write_date else None,
                    "category_id": article.category_id,
                    "category_code": article.category.code if article.category else "",
                    "category_name": article.category.name if article.category else "",
                    "content": (article.content or "")[:200],
                    "url": article.url,
                    "image_url": article.image_url or "",
                    "keywords": [ak.keyword.name for ak in article.article_keywords.all()],
                    "title_highlight": None,
                    "content_highlight": None,
                    "search_score": 0.0,
                }
            )

        return rows, total

    @staticmethod
    def _resolve_category_id(category: str) -> Optional[int]:
        """카테고리 코드(또는 숫자 ID 문자열)를 DB category_id로 변환한다.

        - 숫자 문자열이면 해당 ID의 카테고리가 존재하는지 확인
        - 문자열이면 code 필드로 검색
        - 찾지 못하면 None 반환 (필터 생략)
        """
        from django.apps import apps

        Category = apps.get_model("articles", "Category")

        # 숫자 ID로 전달된 경우
        try:
            cat_id = int(category)
            if Category.objects.filter(id=cat_id).exists():
                return cat_id
        except (TypeError, ValueError):
            pass

        # 카테고리 코드로 검색
        cat = Category.objects.filter(code=category).values_list("id", flat=True).first()
        if cat is not None:
            return cat

        # 카테고리 이름으로 검색 (fallback)
        cat = Category.objects.filter(name=category).values_list("id", flat=True).first()
        return cat

    @classmethod
    def _normalize_pagination(cls, page: int, limit: int) -> Tuple[int, int]:
        safe_page = max(1, int(page or 1))
        safe_limit = max(1, min(int(limit or 10), 50))
        return safe_page, safe_limit

    # "전체" 및 동등 키워드 → 필터 없음(전체 조회)
    _ALL_CATEGORIES = frozenset({"전체", "all", "ALL", ""})

    @classmethod
    def _normalize_category(cls, category: Optional[str]) -> Optional[str]:
        """카테고리 파라미터를 정규화한다.

        None, 빈 문자열, "전체" 등 '전체 조회' 의미의 값은 None으로 변환하여
        하위 메서드에서 카테고리 필터를 생략하도록 한다.
        """
        if category is None:
            return None
        normalized = str(category).strip()
        if not normalized or normalized in cls._ALL_CATEGORIES:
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
        """Circuit Breaker 상태를 스레드 안전하게 확인한다."""
        with cls._lock:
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
        """검색 성공 시 Circuit Breaker를 CLOSED로 복구한다."""
        with cls._lock:
            cls._state = CircuitState.CLOSED
            cls._failure_count = 0

    @classmethod
    def _on_failure(cls):
        """검색 실패 시 failure_count를 증가시키고 임계값 초과 시 OPEN으로 전환한다."""
        with cls._lock:
            cls._failure_count += 1
            cls._last_failure_time = time.time()
            if cls._failure_count >= cls._failure_threshold:
                cls._state = CircuitState.OPEN
            elif cls._state == CircuitState.HALF_OPEN:
                cls._state = CircuitState.OPEN
