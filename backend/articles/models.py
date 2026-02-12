import datetime
import logging
import random
from typing import List

from django.conf import settings
from django.db import models
from django.db.models import Avg, Case, Count, F, IntegerField, Prefetch, When
from django.db.models.functions import TruncDate
from django.utils import timezone

from common.url_utils import canonicalize_url

try:
    from pgvector.django import CosineDistance, VectorField
except Exception:  # pragma: no cover
    CosineDistance = None
    VectorField = None

logger = logging.getLogger("articles")


class Category(models.Model):
    """기사 카테고리."""

    code = models.CharField("카테고리 코드", max_length=20, unique=True)
    name = models.CharField("카테고리명", max_length=50)
    display_order = models.IntegerField("표시 순서", default=0)
    is_active = models.BooleanField("활성 여부", default=True)
    created_at = models.DateTimeField("생성시각", auto_now_add=True)

    class Meta:
        db_table = "mynews_category"
        ordering = ["display_order"]
        verbose_name = "카테고리"
        verbose_name_plural = "카테고리 목록"

    def __str__(self):
        return self.name


class Source(models.Model):
    """기사 출처."""

    name = models.CharField("출처명", max_length=100, unique=True)
    domain = models.CharField("도메인", max_length=200, unique=True)
    logo_url = models.CharField("로고 URL", max_length=500, blank=True, default="")
    is_active = models.BooleanField("활성 여부", default=True)
    created_at = models.DateTimeField("생성시각", auto_now_add=True)

    class Meta:
        db_table = "mynews_source"
        verbose_name = "출처"
        verbose_name_plural = "출처 목록"

    def __str__(self):
        return self.name


class Article(models.Model):
    """뉴스 기사."""

    source = models.ForeignKey(
        Source, on_delete=models.SET_NULL, null=True, blank=True, related_name="articles"
    )
    category = models.ForeignKey(
        Category, on_delete=models.SET_NULL, null=True, blank=True, related_name="articles"
    )
    title = models.CharField("제목", max_length=300)
    summary = models.CharField("요약", max_length=500, blank=True, default="")
    writer = models.CharField("작성자", max_length=255, blank=True, default="")
    write_date = models.DateTimeField("작성일시")
    content = models.TextField("본문")
    url = models.CharField("원문 URL", max_length=500, unique=True)
    canonical_url = models.CharField(
        "정규화 URL",
        max_length=700,
        unique=True,
        null=True,
        blank=True,
    )
    image_url = models.CharField("이미지 URL", max_length=500, blank=True, default="")
    view_count = models.IntegerField("조회수", default=0)
    like_count = models.IntegerField("좋아요수", default=0)
    ai_summary = models.TextField("AI 요약", null=True, blank=True, default=None)
    if VectorField:
        embedding = VectorField(dimensions=1536, null=True, blank=True)
    else:
        embedding = models.JSONField("임베딩", null=True, blank=True, default=list)
    created_at = models.DateTimeField("생성시각", auto_now_add=True)
    updated_at = models.DateTimeField("수정시각", auto_now=True)
    deleted_at = models.DateTimeField("삭제시각", null=True, blank=True)

    class Meta:
        db_table = "mynews_article"
        ordering = ["-write_date"]
        verbose_name = "기사"
        verbose_name_plural = "기사 목록"
        indexes = [
            models.Index(fields=["category", "-write_date"], name="idx_article_category_date"),
            models.Index(fields=["-view_count"], name="idx_article_view_count"),
            models.Index(fields=["-like_count"], name="idx_article_like_count"),
            models.Index(fields=["deleted_at"], name="idx_article_deleted_at"),
        ]

    def __str__(self):
        return self.title

    @classmethod
    def _base_queryset(cls):
        return cls.objects.filter(deleted_at__isnull=True).select_related(
            "category", "source"
        ).prefetch_related(
            Prefetch(
                "article_keywords",
                queryset=ArticleKeyword.objects.select_related("keyword"),
            )
        )

    @classmethod
    def get_article_list(cls, category="", page=1, limit=10, sort_by="latest"):
        """기사 목록을 카테고리/정렬 기준으로 조회한다.

        Args:
            category: 카테고리 코드 (빈 문자열이면 전체 조회)
            page: 페이지 번호 (1-based)
            limit: 페이지당 기사 수
            sort_by: 정렬 기준 ('latest' | 'popular')
        """
        offset = (page - 1) * limit
        queryset = cls._base_queryset()
        if category:
            if str(category).isdigit():
                queryset = queryset.filter(category_id=int(category))
            else:
                queryset = queryset.filter(category__code=category)
        total_count = queryset.count()
        order_by = "-view_count" if sort_by == "popular" else "-write_date"
        return list(queryset.order_by(order_by)[offset : offset + limit]), total_count

    @classmethod
    def get_recommendation_article_list(
        cls, user_id: int, category="", page=1, limit=10, algorithm="cosine"
    ):
        """추천 기사 목록을 조회한다.

        Args:
            user_id: 사용자 ID
            category: 카테고리 코드 (빈 문자열이면 전체 조회)
            page: 페이지 번호 (1-based)
            limit: 페이지당 기사 수
            algorithm: 추천 알고리즘 ('cosine' | 'keyword' | 'category' | 'random')
        """
        offset = (page - 1) * limit
        liked_ids = UserArticleInteraction.objects.filter(
            user_id=user_id, interaction_type="like"
        ).values_list("article_id", flat=True)
        queryset = cls._base_queryset().exclude(id__in=liked_ids)
        if category:
            queryset = queryset.filter(category__code=category)
        total_count = queryset.count()

        if algorithm == "cosine" and CosineDistance:
            avg_embedding = (
                UserArticleInteraction.objects.filter(
                    user_id=user_id, interaction_type="like"
                ).aggregate(Avg("article__embedding")).get("article__embedding__avg")
            )
            if avg_embedding is not None:
                qs = queryset.order_by(CosineDistance("embedding", avg_embedding))
                return list(qs[offset : offset + limit]), total_count

        if algorithm == "category":
            category_counts = (
                cls.objects.filter(id__in=liked_ids)
                .values("category")
                .annotate(count=Count("category"))
                .order_by("-count")
            )
            preferred = [item["category"] for item in category_counts]
            qs = queryset.annotate(
                category_priority=Case(
                    *[When(category=cat, then=idx) for idx, cat in enumerate(preferred)],
                    default=len(preferred),
                    output_field=IntegerField(),
                )
            ).order_by("category_priority", "-write_date")
            return list(qs[offset : offset + limit]), total_count

        if algorithm == "keyword":
            keywords = (
                ArticleKeyword.objects.filter(article_id__in=liked_ids)
                .values("keyword__name")
                .annotate(c=Count("keyword_id"))
                .order_by("-c")[:10]
            )
            top_keywords = [row["keyword__name"] for row in keywords]
            qs = queryset.filter(article_keywords__keyword__name__in=top_keywords).distinct()
            return list(qs.order_by("-write_date")[offset : offset + limit]), total_count

        if algorithm == "random":
            rows = list(queryset[offset : offset + limit])
            random.shuffle(rows)
            return rows, total_count

        return list(queryset.order_by("-write_date")[offset : offset + limit]), total_count

    @classmethod
    def get_my_favorite_category(cls, user_id: int) -> dict:
        rows = (
            cls.objects.filter(
                interactions__user_id=user_id,
                interactions__interaction_type="like",
                deleted_at__isnull=True,
            )
            .values("category__name")
            .annotate(count=Count("category"))
            .order_by("-count")
        )
        return {(row["category__name"] or "미분류"): row["count"] for row in rows}

    @classmethod
    def get_my_favorite_key_word(cls, user_id: int) -> dict:
        rows = (
            ArticleKeyword.objects.filter(
                article__interactions__user_id=user_id,
                article__interactions__interaction_type="like",
                article__deleted_at__isnull=True,
            )
            .values("keyword__name")
            .annotate(count=Count("keyword_id"))
            .order_by("-count")[:5]
        )
        return {row["keyword__name"]: row["count"] for row in rows}

    @classmethod
    def get_number_of_written_articles(cls, user_id: int) -> dict:
        end_date = timezone.now().date()
        start_date = end_date - datetime.timedelta(days=6)
        rows = (
            cls.objects.filter(
                interactions__user_id=user_id,
                interactions__interaction_type="read",
                interactions__interaction_date__date__range=(start_date, end_date),
                deleted_at__isnull=True,
            )
            .annotate(date=TruncDate("interactions__interaction_date"))
            .values("date", "id")
            .distinct()
            .values("date")
            .annotate(count=Count("id", distinct=True))
            .order_by("date")
        )
        result = {}
        d = start_date
        while d <= end_date:
            result[d.strftime("%Y-%m-%d")] = 0
            d += datetime.timedelta(days=1)
        for row in rows:
            if row["date"]:
                result[row["date"].strftime("%Y-%m-%d")] = row["count"]
        return result

    @classmethod
    def get_favorite_articles(cls, user_id: int) -> List[dict]:
        rows = (
            cls.objects.filter(
                interactions__user_id=user_id,
                interactions__interaction_type="like",
                deleted_at__isnull=True,
            )
            .order_by("-interactions__interaction_date")[:10]
            .values("id", "title", "writer", "write_date")
        )
        return list(rows)

    @classmethod
    def post_article(
        cls,
        title: str,
        writer: str,
        write_date: datetime.datetime,
        category: str,
        content: str,
        url: str,
        keywords: list = None,
        embedding: list = None,
    ):
        category_obj = Category.objects.filter(code=category).first() if category else None
        article = cls.objects.create(
            title=title,
            writer=writer,
            write_date=write_date,
            category=category_obj,
            content=content,
            url=url,
            canonical_url=canonicalize_url(url) or url,
            embedding=embedding or None,
        )
        for kw_name in keywords or []:
            keyword_obj, _ = Keyword.objects.get_or_create(name=kw_name)
            ArticleKeyword.objects.get_or_create(article=article, keyword=keyword_obj)
            Keyword.objects.filter(id=keyword_obj.id).update(count=models.F("count") + 1)
        cls._sync_to_elasticsearch(article, keywords or [])
        return article

    @classmethod
    def _sync_to_elasticsearch(cls, article, keywords: list):
        """단건 기사를 ES에 동기화한다.

        문서 구조는 sync_elasticsearch 관리 커맨드의 _article_to_es_doc()과 일치시킨다.
        """
        try:
            from elasticsearch import Elasticsearch

            es = Elasticsearch(getattr(settings, "ES_URL", "http://localhost:9200"))
            es.index(
                index=getattr(settings, "ES_INDEX_NAME", "news"),
                id=article.id,
                document={
                    "id": article.id,
                    "title": article.title,
                    "summary": article.summary or "",
                    "content": article.content or "",
                    "writer": article.writer or "",
                    "write_date": article.write_date.isoformat() if article.write_date else None,
                    "category_id": article.category_id,
                    "category_code": article.category.code if article.category else "",
                    "category_name": article.category.name if article.category else "",
                    "source_id": article.source_id,
                    "source_name": article.source.name if article.source else "",
                    "keywords": keywords,
                    "url": article.url,
                    "image_url": article.image_url or "",
                    "view_count": article.view_count,
                    "like_count": article.like_count,
                    "created_at": article.created_at.isoformat() if article.created_at else None,
                    "embedding": list(article.embedding) if article.embedding else None,
                },
            )
        except Exception:
            logger.warning("Elasticsearch 동기화 실패", exc_info=True)


class Keyword(models.Model):
    """기사 키워드."""

    name = models.CharField("키워드", max_length=100, unique=True)
    count = models.IntegerField("사용 횟수", default=0)
    created_at = models.DateTimeField("생성시각", auto_now_add=True)

    class Meta:
        db_table = "mynews_keyword"
        ordering = ["-count"]
        verbose_name = "키워드"
        verbose_name_plural = "키워드 목록"

    def __str__(self):
        return self.name


class ArticleKeyword(models.Model):
    """기사-키워드 연결."""

    article = models.ForeignKey(Article, on_delete=models.CASCADE, related_name="article_keywords")
    keyword = models.ForeignKey(Keyword, on_delete=models.CASCADE, related_name="article_keywords")
    relevance_score = models.DecimalField("관련도 점수", max_digits=5, decimal_places=4, default=1.0)
    created_at = models.DateTimeField("생성시각", auto_now_add=True)

    class Meta:
        db_table = "mynews_articlekeyword"
        unique_together = ["article", "keyword"]
        verbose_name = "기사-키워드"
        verbose_name_plural = "기사-키워드 목록"

    def __str__(self):
        return f"{self.article_id}-{self.keyword_id}"


class UserArticleInteraction(models.Model):
    """사용자-기사 상호작용."""

    INTERACTION_TYPES = [("like", "좋아요"), ("read", "읽음")]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="article_interactions",
    )
    article = models.ForeignKey(Article, on_delete=models.CASCADE, related_name="interactions")
    interaction_type = models.CharField("상호작용 유형", max_length=10, choices=INTERACTION_TYPES)
    interaction_date = models.DateTimeField("상호작용 시각", auto_now_add=True)
    reading_duration_seconds = models.IntegerField("읽기 시간(초)", default=0)
    created_at = models.DateTimeField("생성시각", auto_now_add=True)

    class Meta:
        db_table = "mynews_userarticleinteraction"
        unique_together = ["user", "article", "interaction_type"]
        verbose_name = "사용자 기사 상호작용"
        verbose_name_plural = "사용자 기사 상호작용 목록"
        indexes = [
            models.Index(fields=["user", "interaction_type"], name="idx_interaction_user_type"),
            models.Index(fields=["user", "-interaction_date"], name="idx_interaction_user_date"),
        ]

    @classmethod
    def create_like(cls, user, article):
        return cls.objects.create(user=user, article=article, interaction_type="like")

    @classmethod
    def create_read(cls, user, article):
        obj, _ = cls.objects.get_or_create(user=user, article=article, interaction_type="read")
        return obj

    @classmethod
    def delete_like(cls, user, article):
        cls.objects.filter(user=user, article=article, interaction_type="like").delete()

    @classmethod
    def update_reading_duration(cls, user, article, seconds: int):
        """읽기 시간을 누적 업데이트한다.

        1회 보고 최대 3600초(1시간) 제한 — 탭 방치 방지.
        """
        clamped = max(0, min(seconds, 3600))
        if clamped == 0:
            return
        obj, _ = cls.objects.get_or_create(
            user=user, article=article, interaction_type="read",
        )
        cls.objects.filter(id=obj.id).update(
            reading_duration_seconds=F("reading_duration_seconds") + clamped,
        )

    @classmethod
    def is_liked_by_user(cls, user, article) -> bool:
        return cls.objects.filter(user=user, article=article, interaction_type="like").exists()

