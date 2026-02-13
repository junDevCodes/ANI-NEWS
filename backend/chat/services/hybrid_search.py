"""
하이브리드 검색 서비스 (HybridSearchService)

ES 텍스트 검색(Nori) + kNN 벡터 검색(cosine)을 수행하고
Reciprocal Rank Fusion(RRF)으로 통합 랭킹한다.

DATA_PIPELINE_CONTRACT.md에 정의된 필드명/타입을 준수한다.
"""

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from functools import reduce
from typing import Any, Dict, List, Optional

from django.conf import settings
from django.db.models import Q
from django.utils import timezone

logger = logging.getLogger("chat")


# ============================================================
# 검색 결과 데이터 클래스
# ============================================================

@dataclass
class SearchResult:
    """하이브리드 검색 결과 — RAG 파이프라인에서 기사 컨텍스트로 사용"""
    id: str                              # ES document _id
    title: str                           # 기사 제목
    summary: str                         # 기사 요약
    content: str                         # 기사 전문 (RAG 컨텍스트용)
    url: str                             # 원문 URL
    category: str                        # category_name 코드
    source: str                          # source_name 출처명
    write_date: str                      # 작성일시
    keywords: List[str] = field(default_factory=list)  # 키워드 태그
    image_url: str = ""                  # 대표 이미지 URL
    text_score: float = 0.0              # 텍스트 검색 스코어
    vector_score: float = 0.0            # 벡터 검색 스코어
    rrf_score: float = 0.0               # RRF 통합 스코어
    highlight_title: str = ""            # 하이라이트된 제목
    highlight_content: str = ""          # 하이라이트된 본문 스니펫


# ============================================================
# 하이브리드 검색 서비스
# ============================================================

class HybridSearchService:
    """ES 텍스트 + kNN 벡터 하이브리드 검색 서비스.

    검색 흐름:
    1. 키워드를 공백 결합하여 쿼리 문자열 생성
    2. ES multi_match 텍스트 검색 (Nori 한국어 분석기)
    3. 쿼리 임베딩 생성 → ES kNN 벡터 검색
    4. RRF(Reciprocal Rank Fusion)로 양쪽 스코어 통합
    5. RRF 스코어 내림차순으로 정렬, limit 적용

    계약 준수 상수 (DATA_PIPELINE_CONTRACT.md):
    - CATEGORY_FIELD = "category_code"
    - DATE_FIELD = "write_date"
    - EMBEDDING_FIELD = "embedding"
    - EMBEDDING_DIMS = 1536
    """

    # ---- 계약 준수 상수 (DATA_PIPELINE_CONTRACT.md) ----
    CATEGORY_FIELD = "category_code"
    DATE_FIELD = "write_date"
    # ES 인덱스에서 write_date가 text 타입일 경우 range 필터용 keyword 서브필드
    DATE_FILTER_FIELD = "write_date.keyword"
    EMBEDDING_FIELD = "embedding"
    EMBEDDING_DIMS = 1536
    EMBEDDING_MODEL = "text-embedding-3-small"

    # ---- 검색 파라미터 ----
    TEXT_SEARCH_FIELDS = ["title^3", "content^1", "keywords^2"]
    RRF_K = 60          # RRF 상수 (MS 논문 권장값)
    KNN_NUM_CANDIDATES = 100  # kNN 후보 수
    VECTOR_FALLBACK_NOTICE = (
        "일치하는 항목이 없습니다. 검색 결과와 비슷한 항목을 보여드리겠습니다."
    )

    def __init__(self):
        self.es_url = getattr(settings, "ES_URL", "http://localhost:9200")
        self.es_index = getattr(settings, "ES_INDEX_NAME", "news")
        self._es_client = None  # 지연 초기화: 커넥션 풀링 재사용
        self._last_search_meta: Dict[str, Any] = {
            "text_failed": False,
            "vector_failed": False,
            "used_vector_fallback": False,
            "notice_message": "",
        }

    def get_last_search_meta(self) -> Dict[str, Any]:
        """가장 최근 검색의 실행 메타 정보를 반환한다."""
        return dict(self._last_search_meta)

    @property
    def _es(self):
        """Elasticsearch 클라이언트를 지연 초기화하여 커넥션 풀링을 재사용한다."""
        if self._es_client is None:
            from elasticsearch import Elasticsearch
            self._es_client = Elasticsearch(
                self.es_url,
                request_timeout=5,
                max_retries=1,
                retry_on_timeout=False,
            )
        return self._es_client

    # ============================================================
    # 메인 검색 인터페이스
    # ============================================================

    def search(
        self,
        keywords: Optional[List[str]],
        category: Optional[str] = None,
        time_range: Optional[str] = None,
        limit: int = 20,
        enable_vector: bool = True,
        pg_fallback: bool = False,
    ) -> List[SearchResult]:
        """하이브리드 검색을 실행한다.

        Args:
            keywords: 검색 키워드 리스트 (IntentClassifier에서 추출)
            category: 카테고리 코드 (예: "economy")
            time_range: 시간 범위 ("today", "week", "month")
            limit: 최대 결과 수
            enable_vector: 벡터 검색 활성화 여부
            pg_fallback: ES 검색 실패 시 PostgreSQL fallback 사용 여부

        Returns:
            RRF 스코어 내림차순으로 정렬된 SearchResult 리스트
        """
        self._last_search_meta = {
            "text_failed": False,
            "vector_failed": False,
            "used_vector_fallback": False,
            "notice_message": "",
        }

        # 키워드, 카테고리, 시간 필터 모두 없으면 검색 불가
        if not keywords and not category and not time_range:
            return []

        query_text = " ".join(keywords) if keywords else ""
        filters = self._build_filters(category, time_range)

        text_results = []
        knn_results = []

        # 키워드가 있을 때만 ES 텍스트/벡터 검색 실행
        if query_text:
            try:
                text_results = self._search_text(query_text, filters, limit)
            except Exception:
                logger.warning("ES 텍스트 검색 실패", exc_info=True)
                self._last_search_meta["text_failed"] = True

            if enable_vector:
                try:
                    query_embedding = self._generate_query_embedding(query_text)
                    if query_embedding:
                        knn_results = self._search_knn(query_embedding, filters, limit)
                except Exception:
                    logger.warning("ES 벡터 검색 실패", exc_info=True)
                    self._last_search_meta["vector_failed"] = True

        # 텍스트 검색이 실패했거나 결과가 없고 벡터 결과만 있는 경우 안내 메시지 제공
        if (
            self._last_search_meta["text_failed"]
            or (query_text and not text_results)
        ) and knn_results:
            self._last_search_meta["used_vector_fallback"] = True
            self._last_search_meta["notice_message"] = self.VECTOR_FALLBACK_NOTICE

        # ES 결과가 있으면 RRF 퓨전 반환
        if text_results or knn_results:
            fused = self._fuse_scores_rrf(text_results, knn_results)
            return fused[:limit]

        # ES 결과 없음 → PG fallback 시도
        if pg_fallback:
            logger.info(
                "ES 검색 결과 없음 — PG fallback 실행 (keywords=%s, category=%s)",
                keywords, category,
            )
            return self._search_postgresql(keywords or [], category, time_range, limit)

        return []

    # ============================================================
    # ES 텍스트 검색 (multi_match, Nori)
    # ============================================================

    # 날짜 최신성 가중치 파라미터
    RECENCY_DECAY_SCALE = "7d"     # 7일 이내 기사는 거의 감점 없음
    RECENCY_DECAY_OFFSET = "1d"    # 1일 이내는 완전 만점
    RECENCY_DECAY_VALUE = 0.5      # scale 거리에서 점수가 50%로 감쇠
    RECENCY_BOOST_WEIGHT = 1.5     # 최신성 가중치 (텍스트 점수와 곱하기)

    def _search_text(
        self, query: str, filters: List[Dict], limit: int
    ) -> List[Dict]:
        """ES multi_match 텍스트 검색 (날짜 최신성 가중치 포함)

        function_score + gauss decay를 사용하여 최신 기사에 더 높은
        점수를 부여한다. write_date가 date 타입이 아닌 인덱스에서는
        gauss가 실패하므로, 실패 시 일반 bool 쿼리로 fallback한다.
        """
        es = self._es

        bool_query: Dict[str, Any] = {
            "must": [{
                "multi_match": {
                    "query": query,
                    "fields": self.TEXT_SEARCH_FIELDS,
                    "type": "best_fields",
                    "fuzziness": "AUTO",
                }
            }],
            "filter": filters,
        }

        highlight_config = {
            "fields": {
                "title": {"pre_tags": ["<mark>"], "post_tags": ["</mark>"]},
                "content": {
                    "pre_tags": ["<mark>"],
                    "post_tags": ["</mark>"],
                    "fragment_size": 200,
                    "number_of_fragments": 1,
                },
            }
        }

        # function_score + gauss decay 시도 (write_date가 date 타입일 때만 동작)
        origin_date = timezone.now().strftime("%Y-%m-%dT%H:%M:%S")
        function_score_query: Dict[str, Any] = {
            "function_score": {
                "query": {"bool": bool_query},
                "functions": [
                    {
                        "gauss": {
                            self.DATE_FIELD: {
                                "origin": origin_date,
                                "scale": self.RECENCY_DECAY_SCALE,
                                "offset": self.RECENCY_DECAY_OFFSET,
                                "decay": self.RECENCY_DECAY_VALUE,
                            }
                        },
                        "weight": self.RECENCY_BOOST_WEIGHT,
                    }
                ],
                "score_mode": "sum",
                "boost_mode": "multiply",
            }
        }

        try:
            result = es.search(
                index=self.es_index,
                query=function_score_query,
                size=limit,
                highlight=highlight_config,
            )
            return (result or {}).get("hits", {}).get("hits", [])
        except Exception:
            logger.info("gauss decay 실패 — 일반 bool 쿼리로 fallback")

        # fallback: gauss 없이 텍스트 관련도만으로 검색
        result = es.search(
            index=self.es_index,
            query={"bool": bool_query},
            size=limit,
            highlight=highlight_config,
        )

        return (result or {}).get("hits", {}).get("hits", [])

    # ============================================================
    # ES kNN 벡터 검색
    # ============================================================

    def _search_knn(
        self, query_embedding: List[float], filters: List[Dict], limit: int
    ) -> List[Dict]:
        """ES kNN 벡터 검색 (cosine similarity)"""
        es = self._es

        # kNN 쿼리 구성
        knn_params = {
            "field": self.EMBEDDING_FIELD,
            "query_vector": query_embedding,
            "k": limit,
            "num_candidates": self.KNN_NUM_CANDIDATES,
        }

        # 필터가 있으면 kNN에도 적용
        if filters:
            knn_params["filter"] = {"bool": {"filter": filters}}

        result = es.search(
            index=self.es_index,
            knn=knn_params,
            size=limit,
        )

        return (result or {}).get("hits", {}).get("hits", [])

    # ============================================================
    # 쿼리 임베딩 생성
    # ============================================================

    def _generate_query_embedding(self, text: str) -> Optional[List[float]]:
        """GMS(OpenAI-compatible)로 쿼리 텍스트 임베딩 벡터를 생성한다.

        Args:
            text: 임베딩할 텍스트

        Returns:
            1536차원 float 리스트 또는 None (실패 시)
        """
        api_key = getattr(settings, "GMS_KEY", "")
        if not api_key:
            logger.debug("GMS_KEY 미설정 — 벡터 검색 건너뜀")
            return None

        try:
            from openai import OpenAI

            model = getattr(settings, "GMS_EMBEDDING_MODEL", self.EMBEDDING_MODEL)
            dimensions = int(getattr(settings, "GMS_EMBEDDING_DIMENSIONS", self.EMBEDDING_DIMS))
            client = OpenAI(
                api_key=api_key,
                base_url=getattr(
                    settings,
                    "GMS_OPENAI_BASE_URL",
                    "https://gms.ssafy.io/gmsapi/api.openai.com/v1",
                ),
                timeout=5,
            )

            response = client.embeddings.create(
                model=model,
                input=text,
                dimensions=dimensions,
            )

            if response.data:
                return response.data[0].embedding
            return None

        except Exception:
            logger.warning("쿼리 임베딩 생성 실패", exc_info=True)
            return None

    # ============================================================
    # RRF (Reciprocal Rank Fusion) 스코어 퓨전
    # ============================================================

    def _fuse_scores_rrf(
        self,
        text_hits: List[Dict],
        knn_hits: List[Dict],
    ) -> List[SearchResult]:
        """텍스트 검색과 kNN 검색 결과를 RRF로 통합한다.

        RRF 공식: score(doc) = 1/(k + rank_text) + 1/(k + rank_knn)
        k = 60 (MS 논문 권장값)

        Args:
            text_hits: ES 텍스트 검색 hits 리스트
            knn_hits: ES kNN 검색 hits 리스트

        Returns:
            RRF 스코어 내림차순으로 정렬된 SearchResult 리스트
        """
        if not text_hits and not knn_hits:
            return []

        k = self.RRF_K

        # 문서 ID 기반 결과 누적 딕셔너리
        # key: doc_id, value: {"result": SearchResult, "rrf": float}
        merged: Dict[str, Dict[str, Any]] = {}

        # 텍스트 검색 결과에서 RRF 스코어 계산
        for rank, hit in enumerate(text_hits, start=1):
            doc_id = hit.get("_id", "")
            rrf_contribution = 1.0 / (k + rank)

            if doc_id in merged:
                merged[doc_id]["rrf"] += rrf_contribution
                merged[doc_id]["result"].text_score = float(hit.get("_score") or 0.0)
            else:
                result = self._hit_to_search_result(hit)
                result.text_score = float(hit.get("_score") or 0.0)
                merged[doc_id] = {"result": result, "rrf": rrf_contribution}

        # kNN 검색 결과에서 RRF 스코어 계산
        for rank, hit in enumerate(knn_hits, start=1):
            doc_id = hit.get("_id", "")
            rrf_contribution = 1.0 / (k + rank)

            if doc_id in merged:
                merged[doc_id]["rrf"] += rrf_contribution
                merged[doc_id]["result"].vector_score = float(hit.get("_score") or 0.0)
            else:
                result = self._hit_to_search_result(hit)
                result.vector_score = float(hit.get("_score") or 0.0)
                merged[doc_id] = {"result": result, "rrf": rrf_contribution}

        # RRF 스코어를 SearchResult에 반영하고 정렬
        results = []
        for entry in merged.values():
            entry["result"].rrf_score = entry["rrf"]
            results.append(entry["result"])

        results.sort(key=lambda r: r.rrf_score, reverse=True)
        return results

    # ============================================================
    # 필터 구성
    # ============================================================

    def _build_filters(
        self, category: Optional[str], time_range: Optional[str]
    ) -> List[Dict]:
        """ES 검색 필터를 구성한다.

        Args:
            category: 카테고리 코드 (예: "economy")
            time_range: 시간 범위 ("today", "week", "month")

        Returns:
            ES bool query filter 리스트
        """
        filters = []

        if category:
            filters.append({"term": {self.CATEGORY_FIELD: category}})

        if time_range:
            gte_date = self._time_range_to_date(time_range)
            if gte_date:
                filters.append({
                    "range": {
                        self.DATE_FILTER_FIELD: {
                            "gte": gte_date,
                        }
                    }
                })

        return filters

    # 시간 필터 점진적 완화 순서 (today → 3days → week → month → None)
    TIME_RANGE_ESCALATION = {
        "today": "3days",
        "3days": "week",
        "week": "month",
        "month": None,
    }

    @classmethod
    def get_next_time_range(cls, current: Optional[str]) -> Optional[str]:
        """현재 시간 범위의 다음 완화 단계를 반환한다. None이면 더 이상 완화 불가."""
        if current is None:
            return None
        return cls.TIME_RANGE_ESCALATION.get(current)

    @staticmethod
    def _time_range_to_date(time_range: str) -> Optional[str]:
        """시간 범위 문자열을 ES range 쿼리용 날짜 문자열로 변환"""
        now = timezone.now()

        if time_range == "today":
            target = now.replace(hour=0, minute=0, second=0, microsecond=0)
        elif time_range == "3days":
            target = now - timedelta(days=3)
        elif time_range == "week":
            target = now - timedelta(days=7)
        elif time_range == "month":
            target = now - timedelta(days=30)
        else:
            return None

        return target.strftime("%Y-%m-%d")

    @staticmethod
    def _time_range_to_aware_datetime(time_range: str):
        """시간 범위 문자열을 PG 쿼리용 timezone-aware datetime으로 변환"""
        now = timezone.now()

        if time_range == "today":
            return now.replace(hour=0, minute=0, second=0, microsecond=0)
        if time_range == "3days":
            return now - timedelta(days=3)
        if time_range == "week":
            return now - timedelta(days=7)
        if time_range == "month":
            return now - timedelta(days=30)
        return None

    # ============================================================
    # 헬퍼: ES hit → SearchResult 변환
    # ============================================================

    @staticmethod
    def _hit_to_search_result(hit: Dict) -> SearchResult:
        """ES 검색 hit를 SearchResult로 변환"""
        source = hit.get("_source") or {}
        highlight = hit.get("highlight") or {}

        return SearchResult(
            id=hit.get("_id", ""),
            title=source.get("title", ""),
            summary=source.get("summary", ""),
            content=source.get("content", ""),
            url=source.get("url", ""),
            category=source.get("category_name", ""),
            source=source.get("source_name", ""),
            write_date=source.get("write_date", ""),
            keywords=source.get("keywords") or [],
            image_url=source.get("image_url", ""),
            highlight_title=(highlight.get("title") or [""])[0],
            highlight_content=(highlight.get("content") or [""])[0],
        )

    # ============================================================
    # PostgreSQL Fallback 검색 (ES 실패/미설정 시)
    # ============================================================

    def _search_postgresql(
        self,
        keywords: List[str],
        category: Optional[str],
        time_range: Optional[str],
        limit: int,
    ) -> List[SearchResult]:
        """PostgreSQL에서 기사를 검색한다 (ES fallback).

        키워드가 있으면 title/content에서 icontains로 OR 검색하고,
        카테고리/시간 필터가 있으면 AND로 결합한다.
        키워드 없이 카테고리/시간 필터만 있으면 최신 기사를 반환한다.

        Returns:
            SearchResult 리스트 (최신순 정렬)
        """
        try:
            from django.apps import apps
            Article = apps.get_model("articles", "Article")
        except LookupError:
            logger.warning("Article 모델을 찾을 수 없음 — PG fallback 건너뜀")
            return []

        qs = Article.objects.filter(deleted_at__isnull=True)

        # 키워드 OR 검색 (title/content icontains)
        if keywords:
            keyword_q = reduce(
                lambda a, b: a | b,
                [Q(title__icontains=kw) | Q(content__icontains=kw) for kw in keywords],
            )
            qs = qs.filter(keyword_q)

        # 카테고리 필터
        if category:
            qs = qs.filter(category__code=category)

        # 시간 범위 필터 (PG용 timezone-aware datetime 사용)
        if time_range:
            gte_dt = self._time_range_to_aware_datetime(time_range)
            if gte_dt:
                qs = qs.filter(write_date__gte=gte_dt)

        # 최적화: 필요한 FK만 select_related
        qs = qs.select_related("category", "source").order_by("-write_date")[:limit]

        results = []
        for article in qs:
            results.append(SearchResult(
                id=str(article.id),
                title=article.title or "",
                summary=article.summary or "",
                content=(article.content or "")[:2000],
                url=article.url or "",
                category=article.category.code if article.category else "",
                source=article.source.name if article.source else "",
                write_date=(
                    article.write_date.isoformat()
                    if article.write_date else ""
                ),
                keywords=[],
                image_url=article.image_url or "",
            ))

        logger.info("PG fallback 검색 결과: %d건", len(results))
        return results
