"""
articles 앱 URL 설정

기사 관련 API 엔드포인트를 정의합니다.
"""

from django.urls import path

from articles.views import (
    ArticleBatchSummarizeView,
    ArticleCreateView,
    ArticleCuratedView,
    ArticleDetailView,
    ArticleExploreFeedView,
    ArticleLikeView,
    ArticleListView,
    ArticleReadingTimeView,
    ArticleSearchView,
    ArticleStockView,
    ArticleSummarizeView,
)

app_name = 'articles'

urlpatterns = [
    # 기사 검색 (search는 구체적 패턴이므로 상위에 배치)
    path('search', ArticleSearchView.as_view(), name='article-search'),
    # 큐레이팅 기사 목록
    path('curated', ArticleCuratedView.as_view(), name='article-curated'),
    # 개인화 탐색 피드
    path('explore', ArticleExploreFeedView.as_view(), name='article-explore'),
    # 기사 생성 (관리자 전용)
    path('create', ArticleCreateView.as_view(), name='article-create'),
    # 기사 목록
    path('', ArticleListView.as_view(), name='article-list'),
    # 기사 상세
    path('<int:article_id>', ArticleDetailView.as_view(), name='article-detail'),
    # 기사 좋아요 (POST: 추가, DELETE: 취소, GET: 상태 확인)
    path(
        '<int:article_id>/like',
        ArticleLikeView.as_view(),
        name='article-like',
    ),
    # 기사 AI 요약
    path('<int:article_id>/summarize', ArticleSummarizeView.as_view(), name='article-summarize'),
    # 기사 AI 요약 일괄 생성 (백그라운드)
    path('batch-summarize', ArticleBatchSummarizeView.as_view(), name='article-batch-summarize'),
    # 기사 관련 종목
    path(
        '<int:article_id>/stocks',
        ArticleStockView.as_view(),
        name='article-stocks',
    ),
    # 읽기 시간 보고
    path(
        '<int:article_id>/reading-time',
        ArticleReadingTimeView.as_view(),
        name='article-reading-time',
    ),
]
