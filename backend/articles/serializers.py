"""
articles 앱 시리얼라이저 모듈

기사 관련 요청/응답 시리얼라이저를 정의합니다.
JSON:API 스타일 (type, attributes, relationships, _links) 형식을 사용합니다.
"""

from django.conf import settings
from rest_framework import serializers


# ============================================================
# 관계 데이터 시리얼라이저
# ============================================================

class CategorySerializer(serializers.Serializer):
    """카테고리 시리얼라이저"""

    id = serializers.IntegerField(read_only=True)
    code = serializers.CharField(read_only=True)
    name = serializers.CharField(read_only=True)


class SourceSerializer(serializers.Serializer):
    """출처(언론사) 시리얼라이저"""

    id = serializers.IntegerField(read_only=True)
    name = serializers.CharField(read_only=True)
    domain = serializers.CharField(read_only=True)
    logo_url = serializers.CharField(read_only=True, allow_null=True)


class KeywordSerializer(serializers.Serializer):
    """키워드 시리얼라이저"""

    id = serializers.IntegerField(read_only=True)
    name = serializers.CharField(read_only=True)


# ============================================================
# 기사 목록 시리얼라이저
# ============================================================

class ArticleListSerializer(serializers.Serializer):
    """
    기사 목록 응답 시리얼라이저

    JSON:API 스타일 형식:
    {
        "id": 1,
        "type": "article",
        "attributes": { ... },
        "relationships": { ... },
        "_links": { ... }
    }
    """

    id = serializers.IntegerField(read_only=True)
    type = serializers.SerializerMethodField()
    attributes = serializers.SerializerMethodField()
    relationships = serializers.SerializerMethodField()
    _links = serializers.SerializerMethodField()

    def get_type(self, obj):
        """리소스 타입"""
        return 'article'

    def get_attributes(self, obj):
        """기사 속성 정보"""
        request = self.context.get('request')
        user = getattr(request, 'user', None) if request else None

        # is_liked 상태 확인 (context에 미리 로드된 set 우선 사용)
        is_liked = False
        if user and user.is_authenticated:
            liked_ids = self.context.get('liked_article_ids')
            if liked_ids is not None:
                is_liked = obj.id in liked_ids
            else:
                is_liked = self._check_is_liked(user, obj)

        # like_count 계산
        like_count = getattr(obj, 'like_count', 0)

        return {
            'title': obj.title,
            'summary': getattr(obj, 'summary', ''),
            'writer': obj.writer,
            'write_date': obj.write_date.isoformat() if obj.write_date else None,
            'image_url': getattr(obj, 'image_url', None),
            'view_count': getattr(obj, 'view_count', 0),
            'like_count': like_count,
            'is_liked': is_liked,
        }

    def get_relationships(self, obj):
        """기사 관계 데이터"""
        result = {}

        # 카테고리 관계
        if hasattr(obj, 'category_id') and obj.category_id:
            try:
                category = obj.category
                result['category'] = CategorySerializer(category).data
            except Exception:
                # 카테고리가 문자열인 경우 (스켈레톤 호환)
                result['category'] = {
                    'code': getattr(obj, 'category', ''),
                    'name': getattr(obj, 'category', ''),
                }
        elif hasattr(obj, 'category'):
            # 카테고리가 CharField인 경우 (스켈레톤 호환)
            result['category'] = {
                'code': obj.category,
                'name': obj.category,
            }

        # 출처 관계
        if hasattr(obj, 'source_id') and obj.source_id:
            try:
                source = obj.source
                result['source'] = SourceSerializer(source).data
            except Exception:
                result['source'] = None
        else:
            result['source'] = None

        # 키워드 관계 (ArticleKeyword M:N 중간 테이블 사용)
        # prefetch_related로 미리 로드된 데이터를 사용 (추가 쿼리 방지)
        if hasattr(obj, 'article_keywords'):
            try:
                result['keywords'] = [
                    {
                        'id': ak.keyword.id,
                        'name': ak.keyword.name,
                    }
                    for ak in obj.article_keywords.all()
                ]
            except Exception:
                result['keywords'] = []
        else:
            result['keywords'] = []

        return result

    def get__links(self, obj):
        """HATEOAS 링크 생성"""
        request = self.context.get('request')
        base_url = ''
        if request:
            base_url = request.build_absolute_uri('/api/v1')

        return {
            'self': f"{base_url}/articles/{obj.id}",
            'like': f"{base_url}/articles/{obj.id}/like",
            'stocks': f"{base_url}/articles/{obj.id}/stocks",
        }

    def _check_is_liked(self, user, article):
        """사용자의 좋아요 여부 확인"""
        try:
            # UserArticleInteraction 모델을 동적으로 임포트
            from django.apps import apps
            try:
                interaction_model = apps.get_model(
                    'articles', 'UserArticleInteraction'
                )
            except LookupError:
                return False

            return interaction_model.objects.filter(
                user=user,
                article=article,
                interaction_type='like',
            ).exists()
        except Exception:
            return False


# ============================================================
# 기사 상세 시리얼라이저
# ============================================================

class ArticleDetailSerializer(ArticleListSerializer):
    """
    기사 상세 응답 시리얼라이저

    목록 시리얼라이저를 확장하여 본문, 원본 URL, 관련 기사를 추가합니다.
    """

    def get_attributes(self, obj):
        """기사 속성 정보 (본문 포함)"""
        attrs = super().get_attributes(obj)
        attrs['content'] = obj.content
        attrs['original_url'] = getattr(obj, 'url', '')
        return attrs

    def get_relationships(self, obj):
        """기사 관계 데이터 (관련 기사 포함)"""
        rels = super().get_relationships(obj)

        # 관련 기사 (같은 카테고리, 최대 5개, soft delete 제외)
        try:
            related_qs = obj.__class__.objects.filter(
                category=obj.category,
                deleted_at__isnull=True,
            ).exclude(
                id=obj.id,
            ).order_by('-write_date')[:5]

            rels['related_articles'] = [
                {
                    'id': a.id,
                    'title': a.title,
                    'write_date': a.write_date.isoformat() if a.write_date else None,
                }
                for a in related_qs
            ]
        except Exception:
            rels['related_articles'] = []

        return rels


# ============================================================
# 검색 결과 시리얼라이저
# ============================================================

class ArticleSearchResultSerializer(serializers.Serializer):
    """
    기사 검색 결과 시리얼라이저

    Elasticsearch 검색 결과에서 하이라이트와 관련도 점수를 포함합니다.
    """

    id = serializers.IntegerField(read_only=True)
    title = serializers.CharField(read_only=True)
    writer = serializers.CharField(read_only=True, allow_null=True)
    write_date = serializers.CharField(read_only=True, allow_null=True)
    category = serializers.CharField(read_only=True, allow_null=True)
    content = serializers.CharField(read_only=True, allow_null=True)
    url = serializers.CharField(read_only=True, allow_null=True)
    keywords = serializers.ListField(
        child=serializers.CharField(), read_only=True, default=[]
    )
    # 하이라이트 필드
    title_highlight = serializers.CharField(
        read_only=True, allow_null=True, default=None
    )
    content_highlight = serializers.CharField(
        read_only=True, allow_null=True, default=None
    )
    # 관련도 점수
    relevance_score = serializers.FloatField(
        read_only=True, default=0.0, source='search_score'
    )


# ============================================================
# 기사 생성 시리얼라이저
# ============================================================

class ArticleCreateSerializer(serializers.Serializer):
    """
    기사 생성 요청 시리얼라이저 (관리자 전용)

    새 기사를 생성할 때 필요한 필드를 정의합니다.
    """

    title = serializers.CharField(max_length=300)
    writer = serializers.CharField(max_length=255)
    write_date = serializers.DateTimeField()
    category = serializers.CharField()
    content = serializers.CharField()
    url = serializers.URLField(max_length=500)
    summary = serializers.CharField(max_length=500, required=False, default='')
    image_url = serializers.URLField(max_length=500, required=False, default='')
    keywords = serializers.ListField(
        child=serializers.CharField(), required=False, default=list
    )
    embedding = serializers.ListField(
        child=serializers.FloatField(), required=False, default=list
    )


# ============================================================
# 좋아요 응답 시리얼라이저
# ============================================================

class ArticleLikeResponseSerializer(serializers.Serializer):
    """기사 좋아요 응답 시리얼라이저"""

    article_id = serializers.IntegerField()
    is_liked = serializers.BooleanField()
    like_count = serializers.IntegerField()
