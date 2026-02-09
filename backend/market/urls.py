"""
market 앱 URL 설정

시장 정보 관련 API 엔드포인트를 정의합니다.
"""

from django.urls import path

from market.views import MarketIndicesView, StockDetailView, TrendingStocksView

app_name = 'market'

urlpatterns = [
    # 시장 지수 조회
    path('indices', MarketIndicesView.as_view(), name='market-indices'),
    # 트렌딩 종목 조회
    path('trending', TrendingStocksView.as_view(), name='market-trending'),
    # 종목 상세 조회
    path(
        'stocks/<str:symbol>',
        StockDetailView.as_view(),
        name='market-stock-detail',
    ),
]
