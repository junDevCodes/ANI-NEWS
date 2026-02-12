import logging

from django.db import DatabaseError, IntegrityError, models, transaction
from drf_spectacular.utils import OpenApiExample, OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated

from common.permissions import IsAdminRole
from rest_framework.views import APIView

from articles.serializers import (
    ArticleCreateSerializer,
    ArticleDetailSerializer,
    ArticleLikeResponseSerializer,
    ArticleListSerializer,
    ArticleSearchResultSerializer,
    ReadingTimeRequestSerializer,
)
from articles.services.recommendation_service import RecommendationService
from articles.services.search_service import SearchService
from articles.services.personalized_feed_service import PersonalizedFeedService
from articles.services.summarize_service import SummarizeService
from common.cache import (
    TTL_ARTICLE_LIST,
    TTL_EXPLORE_FEED,
    TTL_RECOMMENDATION,
    article_list_key,
    cache_get,
    cache_set,
    explore_feed_key,
    invalidate_analytics_caches,
    invalidate_article_caches,
    invalidate_explore_caches,
    recommendation_key,
)
from common.exceptions import ArticleNotFoundException, InvalidSearchQueryException, ValidationException
from common.response import error_response, paginated_response, success_response

logger = logging.getLogger("articles")


def _safe_int(value, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _get_article_model():
    from django.apps import apps

    return apps.get_model("articles", "Article")


def _get_interaction_model():
    from django.apps import apps

    return apps.get_model("articles", "UserArticleInteraction")


def _recalculate_user_weights(user_id: int):
    """사용자 카테고리 가중치를 재계산한다."""
    try:
        from dashboard.models import UserCategoryWeight

        UserCategoryWeight.recalculate_for_user(user_id)
    except Exception:
        logger.warning("카테고리 가중치 재계산 실패 (user_id=%s)", user_id, exc_info=True)


def _get_active_article_or_raise(article_model, article_id: int):
    queryset = article_model.objects
    if hasattr(article_model, "deleted_at"):
        queryset = queryset.filter(deleted_at__isnull=True)
    try:
        return queryset.get(id=article_id)
    except article_model.DoesNotExist as exc:
        raise ArticleNotFoundException(article_id=article_id) from exc


@extend_schema_view(
    get=extend_schema(
        tags=["articles"],
        summary="기사 목록 조회",
        parameters=[
            OpenApiParameter("category", str),
            OpenApiParameter("sort", str),
            OpenApiParameter("page", int),
            OpenApiParameter("page_size", int),
        ],
    )
)
class ArticleListView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        Article = _get_article_model()
        category = request.query_params.get("category", "")
        sort_by = request.query_params.get("sort", "latest")
        page_size = max(1, min(_safe_int(request.query_params.get("page_size"), 10), 50))
        page = max(1, _safe_int(request.query_params.get("page"), 1))
        if sort_by not in {"latest", "popular"}:
            sort_by = "latest"

        # 비인증 사용자: 캐시된 데이터 반환
        is_anon = not request.user.is_authenticated
        cache_key = article_list_key(category, sort_by, page, page_size) if is_anon else None
        if cache_key:
            cached = cache_get(cache_key)
            if cached is not None:
                return paginated_response(
                    data=cached["data"],
                    pagination=cached["pagination"],
                    request=request,
                )

        articles, total_count = Article.get_article_list(
            category=category, page=page, limit=page_size, sort_by=sort_by
        )

        # N+1 방지: 인증 사용자의 좋아요 기사 ID를 미리 조회
        ctx = {"request": request}
        if request.user.is_authenticated and articles:
            Interaction = _get_interaction_model()
            article_ids = [a.id for a in articles]
            ctx["liked_article_ids"] = set(
                Interaction.objects.filter(
                    user=request.user,
                    article_id__in=article_ids,
                    interaction_type="like",
                ).values_list("article_id", flat=True)
            )

        serializer = ArticleListSerializer(articles, many=True, context=ctx)
        total_pages = (total_count + page_size - 1) // page_size if total_count else 0
        pagination = {
            "type": "offset",
            "current_page": page,
            "per_page": page_size,
            "total_pages": total_pages,
            "total_count": total_count,
        }

        # 비인증 사용자: 직렬화된 데이터를 캐싱
        if cache_key:
            cache_set(cache_key, {"data": serializer.data, "pagination": pagination}, TTL_ARTICLE_LIST)

        return paginated_response(
            data=serializer.data,
            pagination=pagination,
            request=request,
        )


@extend_schema_view(get=extend_schema(tags=["articles"], summary="기사 상세 조회"))
class ArticleDetailView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, article_id):
        Article = _get_article_model()
        article = _get_active_article_or_raise(Article, article_id)

        Article.objects.filter(id=article.id).update(view_count=models.F("view_count") + 1)
        article.refresh_from_db()

        if request.user.is_authenticated:
            try:
                _get_interaction_model().create_read(request.user, article)
                invalidate_analytics_caches()
                invalidate_explore_caches()
            except (IntegrityError, DatabaseError):
                logger.warning("읽음 상호작용 기록 실패", exc_info=True)

        return success_response(
            data=ArticleDetailSerializer(article, context={"request": request}).data,
            request=request,
        )


@extend_schema_view(
    get=extend_schema(
        tags=["articles"],
        summary="기사 검색",
        description='키워드로 기사를 검색합니다. ES Nori 한국어 형태소 분석 + 하이라이트를 지원합니다.',
        parameters=[
            OpenApiParameter("q", str, description="검색어 (최소 2자)"),
            OpenApiParameter("page", int, description="페이지 번호 (기본 1)"),
            OpenApiParameter("limit", int, description="페이지당 결과 수 (기본 10, 최대 50)"),
            OpenApiParameter("category", str, description="카테고리 코드 필터 (선택)"),
        ],
    )
)
class ArticleSearchView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        query = (request.query_params.get("q") or "").strip()
        if len(query) < 2:
            raise InvalidSearchQueryException()

        page = max(1, _safe_int(request.query_params.get("page"), 1))
        limit = max(1, min(_safe_int(request.query_params.get("limit"), 10), 50))
        category = request.query_params.get("category")
        rows, total_count = SearchService().search(query=query, page=page, limit=limit, category=category)
        total_pages = (total_count + limit - 1) // limit if total_count else 0
        return paginated_response(
            data=ArticleSearchResultSerializer(rows, many=True).data,
            pagination={
                "type": "offset",
                "current_page": page,
                "per_page": limit,
                "total_pages": total_pages,
                "total_count": total_count,
            },
            request=request,
            meta={"query": query},
        )


@extend_schema_view(get=extend_schema(tags=["articles"], summary="큐레이션 기사 조회"))
class ArticleCuratedView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        algorithm = request.query_params.get("algorithm", "cosine")
        category = request.query_params.get("category", "")
        page = max(1, _safe_int(request.query_params.get("page"), 1))
        limit = max(1, min(_safe_int(request.query_params.get("limit"), 10), 50))
        rows, total_count = RecommendationService().get_recommendations(
            user_id=request.user.id,
            category=category,
            page=page,
            limit=limit,
            algorithm=algorithm,
        )
        total_pages = (total_count + limit - 1) // limit if total_count else 0

        # N+1 방지: 좋아요 기사 ID 미리 조회
        ctx = {"request": request}
        if rows:
            Interaction = _get_interaction_model()
            article_ids = [a.id for a in rows]
            ctx["liked_article_ids"] = set(
                Interaction.objects.filter(
                    user=request.user,
                    article_id__in=article_ids,
                    interaction_type="like",
                ).values_list("article_id", flat=True)
            )

        return paginated_response(
            data=ArticleListSerializer(rows, many=True, context=ctx).data,
            pagination={
                "type": "offset",
                "current_page": page,
                "per_page": limit,
                "total_pages": total_pages,
                "total_count": total_count,
            },
            request=request,
            meta={"algorithm": algorithm},
        )


@extend_schema_view(post=extend_schema(tags=["articles"], summary="기사 생성"))
class ArticleCreateView(APIView):
    permission_classes = [IsAdminRole]
    throttle_scope = "article_write"

    def post(self, request):
        serializer = ArticleCreateSerializer(data=request.data)
        if not serializer.is_valid():
            raise ValidationException(errors=_format_field_errors(serializer.errors))
        Article = _get_article_model()
        data = serializer.validated_data
        try:
            article = Article.post_article(
                title=data["title"],
                writer=data["writer"],
                write_date=data["write_date"],
                category=data["category"],
                content=data["content"],
                url=data["url"],
                keywords=data.get("keywords", []),
                embedding=data.get("embedding", []),
            )
        except Exception:
            logger.exception("기사 생성 실패")
            return error_response(
                code="ARTICLE_CREATE_ERROR",
                message="기사 생성 중 오류가 발생했습니다.",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                request=request,
            )
        # 기사 생성 시 목록 캐시 무효화
        invalidate_article_caches()

        return success_response(
            data=ArticleDetailSerializer(article, context={"request": request}).data,
            message="기사가 생성되었습니다.",
            status_code=status.HTTP_201_CREATED,
            request=request,
        )


@extend_schema_view(
    post=extend_schema(
        tags=["articles"],
        summary="기사 좋아요",
        description='기사에 좋아요를 추가합니다 (토글이 아닌 생성 전용).',
        responses={200: ArticleLikeResponseSerializer},
    ),
    delete=extend_schema(
        tags=["articles"],
        summary="기사 좋아요 취소",
        description='기사의 좋아요를 취소합니다.',
        responses={200: ArticleLikeResponseSerializer},
    ),
    get=extend_schema(
        tags=["articles"],
        summary="좋아요 상태 조회",
        description='사용자가 해당 기사에 좋아요를 눌렀는지 확인합니다.',
    ),
)
class ArticleLikeView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "article_like"

    def post(self, request, article_id):
        Article = _get_article_model()
        Interaction = _get_interaction_model()
        article = _get_active_article_or_raise(Article, article_id)

        with transaction.atomic():
            _, created = Interaction.objects.get_or_create(
                user=request.user,
                article=article,
                interaction_type="like",
            )
            if created:
                Article.objects.filter(id=article.id).update(like_count=models.F("like_count") + 1)
                # 좋아요 변경 시 인기순 목록 + 분석 + 탐색 캐시 무효화
                invalidate_article_caches()
                invalidate_analytics_caches()
                invalidate_explore_caches()
        # 좋아요 변경 시 카테고리 가중치 재계산
        _recalculate_user_weights(request.user.id)
        article.refresh_from_db()
        return success_response(
            data=ArticleLikeResponseSerializer(
                {"article_id": article.id, "is_liked": True, "like_count": max(article.like_count, 0)}
            ).data,
            message="좋아요 처리 완료",
            request=request,
        )

    def delete(self, request, article_id):
        Article = _get_article_model()
        Interaction = _get_interaction_model()
        article = _get_active_article_or_raise(Article, article_id)

        with transaction.atomic():
            deleted, _ = Interaction.objects.filter(
                user=request.user, article=article, interaction_type="like"
            ).delete()
            if deleted:
                Article.objects.filter(id=article.id).update(
                    like_count=models.Case(
                        models.When(like_count__gt=0, then=models.F("like_count") - 1),
                        default=0,
                        output_field=models.IntegerField(),
                    )
                )
                # 좋아요 변경 시 인기순 목록 + 분석 + 탐색 캐시 무효화
                invalidate_article_caches()
                invalidate_analytics_caches()
                invalidate_explore_caches()
        # 좋아요 취소 시 카테고리 가중치 재계산
        _recalculate_user_weights(request.user.id)
        article.refresh_from_db()
        return success_response(
            data=ArticleLikeResponseSerializer(
                {"article_id": article.id, "is_liked": False, "like_count": max(article.like_count, 0)}
            ).data,
            message="좋아요 취소 처리 완료",
            request=request,
        )

    def get(self, request, article_id):
        Article = _get_article_model()
        Interaction = _get_interaction_model()
        article = _get_active_article_or_raise(Article, article_id)
        is_liked = Interaction.is_liked_by_user(request.user, article)
        return success_response(
            data=ArticleLikeResponseSerializer(
                {"article_id": article.id, "is_liked": is_liked, "like_count": max(article.like_count, 0)}
            ).data,
            request=request,
        )


@extend_schema_view(get=extend_schema(tags=["articles"], summary="기사 관련 종목 조회"))
class ArticleStockView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, article_id):
        from django.apps import apps

        Article = _get_article_model()
        article = _get_active_article_or_raise(Article, article_id)
        stocks = []
        try:
            ArticleStock = apps.get_model("market", "ArticleStock")
            rows = ArticleStock.objects.filter(article=article).select_related("stock")
            for row in rows:
                stocks.append(
                    {
                        "id": row.stock.id,
                        "symbol": row.stock.symbol,
                        "name": row.stock.name,
                        "market": getattr(row.stock, "market", ""),
                        "relevance_score": float(getattr(row, "relevance_score", 0)),
                        "sentiment": getattr(row, "sentiment", "neutral"),
                        "sentiment_score": float(getattr(row, "sentiment_score", 0)),
                    }
                )
        except Exception:
            logger.warning("관련 종목 조회 실패", exc_info=True)
        return success_response(data={"article_id": article.id, "stocks": stocks}, request=request)


@extend_schema_view(
    get=extend_schema(
        tags=["articles"],
        summary="개인화 탐색 피드",
        description='3-signal scoring (quality + freshness + personal) 기반 개인화 피드. '
                    '비인증 사용자는 콜드스타트(trending) 피드를 받습니다.',
        parameters=[
            OpenApiParameter("tab", str, description="피드 탭 (recommended|top|tech, 기본 recommended)"),
            OpenApiParameter("category", str, description="카테고리 코드 필터 (선택)"),
            OpenApiParameter("page", int, description="페이지 번호 (기본 1)"),
            OpenApiParameter("page_size", int, description="페이지당 결과 수 (기본 12, 최대 50)"),
        ],
    )
)
class ArticleExploreFeedView(APIView):
    """개인화 탐색 피드 뷰

    기존 기사 목록(get_article_list)과 동일한 데이터를 기반으로,
    탭별 개인화 스코어링을 적용하여 재정렬합니다.
    개인화 실패 또는 빈 결과 시 기존 기사 목록으로 즉시 폴백합니다.
    """

    permission_classes = [AllowAny]

    def get(self, request):
        tab = request.query_params.get("tab", "recommended")
        if tab not in {"recommended", "top", "tech"}:
            tab = "recommended"
        category = request.query_params.get("category", "")
        page = max(1, _safe_int(request.query_params.get("page"), 1))
        page_size = max(1, min(_safe_int(request.query_params.get("page_size"), 12), 50))

        # 캐시 확인
        user_id = request.user.id if request.user.is_authenticated else 0
        cache_key = explore_feed_key(user_id, tab, category, page, page_size)
        cached = cache_get(cache_key)
        if cached is not None:
            return paginated_response(
                data=cached["data"],
                pagination=cached["pagination"],
                request=request,
            )

        # 1단계: 개인화 스코어링 시도
        articles = []
        total_count = 0
        try:
            user = request.user if request.user.is_authenticated else None
            service = PersonalizedFeedService(user=user)
            articles, total_count = service.get_feed(
                tab=tab, category=category, page=page, page_size=page_size,
            )
        except Exception:
            logger.warning("개인화 피드 생성 실패, 기본 목록으로 폴백", exc_info=True)

        # 2단계: 빈 결과 → 기존 잘 되는 get_article_list()로 즉시 폴백
        if not articles:
            Article = _get_article_model()
            sort_by = "popular" if tab == "top" else "latest"
            cat_filter = "IT_과학" if tab == "tech" else category
            articles, total_count = Article.get_article_list(
                category=cat_filter, page=page, limit=page_size, sort_by=sort_by,
            )

        # N+1 방지: 인증 사용자의 좋아요 기사 ID를 미리 조회
        ctx = {"request": request}
        if request.user.is_authenticated and articles:
            Interaction = _get_interaction_model()
            article_ids = [a.id for a in articles]
            ctx["liked_article_ids"] = set(
                Interaction.objects.filter(
                    user=request.user,
                    article_id__in=article_ids,
                    interaction_type="like",
                ).values_list("article_id", flat=True)
            )

        serializer = ArticleListSerializer(articles, many=True, context=ctx)
        total_pages = (total_count + page_size - 1) // page_size if total_count else 0
        pagination = {
            "type": "offset",
            "current_page": page,
            "per_page": page_size,
            "total_pages": total_pages,
            "total_count": total_count,
        }

        cache_set(cache_key, {"data": serializer.data, "pagination": pagination}, TTL_EXPLORE_FEED)

        return paginated_response(
            data=serializer.data,
            pagination=pagination,
            request=request,
            meta={"tab": tab},
        )


@extend_schema_view(
    post=extend_schema(
        tags=["articles"],
        summary="읽기 시간 보고",
        description='기사를 읽은 시간(초)을 서버에 보고합니다. 최소 5초, 최대 3600초.',
        request=ReadingTimeRequestSerializer,
        responses={200: None},
        examples=[
            OpenApiExample(
                "읽기 시간 보고 예시",
                value={"duration_seconds": 120},
                request_only=True,
            ),
        ],
    )
)
class ArticleReadingTimeView(APIView):
    """읽기 시간 보고 뷰"""

    permission_classes = [IsAuthenticated]

    def post(self, request, article_id):
        serializer = ReadingTimeRequestSerializer(data=request.data)
        if not serializer.is_valid():
            raise ValidationException(errors=_format_field_errors(serializer.errors))

        duration = serializer.validated_data["duration_seconds"]

        # 최소 5초 미만 무시
        if duration < 5:
            return success_response(
                data={"recorded": False, "reason": "최소 5초 이상이어야 합니다."},
                request=request,
            )

        Article = _get_article_model()
        Interaction = _get_interaction_model()
        article = _get_active_article_or_raise(Article, article_id)

        Interaction.update_reading_duration(request.user, article, duration)
        invalidate_analytics_caches()
        invalidate_explore_caches()
        # 읽기 시간 반영 시 카테고리 가중치 재계산
        _recalculate_user_weights(request.user.id)

        return success_response(
            data={"recorded": True, "duration_seconds": min(duration, 3600)},
            message="읽기 시간이 기록되었습니다.",
            request=request,
        )


@extend_schema_view(post=extend_schema(tags=["articles"], summary="기사 AI 요약 생성"))
class ArticleSummarizeView(APIView):
    permission_classes = [AllowAny]

    def post(self, request, article_id):
        Article = _get_article_model()
        article = _get_active_article_or_raise(Article, article_id)
        summary = SummarizeService().summarize(article)
        if summary is None:
            return error_response(
                code="SUMMARY_UNAVAILABLE",
                message="요약 생성 불가",
                status_code=503,
                request=request,
            )
        return success_response(data={"ai_summary": summary}, request=request)


@extend_schema_view(post=extend_schema(tags=["articles"], summary="기사 AI 요약 일괄 생성 (백그라운드)"))
class ArticleBatchSummarizeView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        article_ids = request.data.get("article_ids", [])
        if not isinstance(article_ids, list) or len(article_ids) == 0:
            return error_response(
                code="INVALID_REQUEST",
                message="article_ids 배열이 필요합니다.",
                status_code=400,
                request=request,
            )
        article_ids = article_ids[:20]

        import threading

        def _summarize_batch(ids):
            Article = _get_article_model()
            svc = SummarizeService()
            qs = Article.objects
            if hasattr(Article, "deleted_at"):
                qs = qs.filter(deleted_at__isnull=True)
            for aid in ids:
                try:
                    article = qs.filter(id=aid).first()
                    if article and not article.ai_summary:
                        svc.summarize(article)
                except Exception:
                    logger.warning("배치 요약 실패: article_id=%s", aid, exc_info=True)

        threading.Thread(target=_summarize_batch, args=(article_ids,), daemon=True).start()

        return success_response(
            data={"queued": len(article_ids)},
            status_code=202,
            request=request,
        )


def _format_field_errors(errors):
    rows = []
    for field, messages in errors.items():
        if isinstance(messages, list):
            for msg in messages:
                rows.append({"field": field, "code": "VALIDATION_ERROR", "message": str(msg)})
        else:
            rows.append({"field": field, "code": "VALIDATION_ERROR", "message": str(messages)})
    return rows

