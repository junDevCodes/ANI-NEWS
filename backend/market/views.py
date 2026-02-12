"""
market 앱 뷰 모듈

시장 지수, 트렌딩 종목, 종목 상세 API를 정의합니다.
"""

import logging

from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView

from common.cache import (
    TTL_MARKET_INDICES,
    TTL_TRENDING_STOCKS,
    cache_get,
    cache_set,
    market_indices_key,
    trending_stocks_key,
)
from common.exceptions import ResourceNotFoundException
from common.response import success_response
from market.serializers import (
    MarketIndexSerializer,
    StockDetailSerializer,
    TrendingStockSerializer,
)

logger = logging.getLogger('django')


# ============================================================
# 모델 동적 임포트 헬퍼
# ============================================================

def _get_stock_model():
    """종목 모델을 동적으로 가져옵니다."""
    from django.apps import apps
    try:
        return apps.get_model('market', 'Stock')
    except LookupError:
        return None


def _get_stock_price_model():
    """시세 모델을 동적으로 가져옵니다."""
    from django.apps import apps
    try:
        return apps.get_model('market', 'StockPrice')
    except LookupError:
        return None


# ============================================================
# 시장 지수 뷰
# ============================================================

@extend_schema_view(
    get=extend_schema(
        tags=['market'],
        summary='시장 지수 조회',
        description='주요 시장 지수 (KOSPI, KOSDAQ 등) 현재 값을 조회합니다.',
    )
)
class MarketIndicesView(APIView):
    """시장 지수 API"""

    permission_classes = [AllowAny]

    def get(self, request):
        """
        주요 시장 지수 조회

        KOSPI, KOSDAQ, S&P 500 등 주요 지수의 현재 값과
        등락 정보를 반환합니다.
        """
        # 캐시 조회
        cache_key = market_indices_key()
        cached = cache_get(cache_key)
        if cached is not None:
            return success_response(data=cached, request=request)

        # 시장 지수 데이터 조회
        indices = self._get_market_indices()
        serializer = MarketIndexSerializer(indices, many=True)

        # 직렬화된 데이터를 캐싱 (Response 객체 대신)
        cache_set(cache_key, serializer.data, TTL_MARKET_INDICES)

        return success_response(
            data=serializer.data,
            request=request,
        )

    def _get_market_indices(self) -> list:
        """
        시장 지수 데이터를 조회합니다.

        DB에서 시장 지수 데이터를 가져옵니다.
        데이터가 없는 경우 빈 리스트를 반환합니다.
        """
        try:
            from django.apps import apps
            MarketIndex = apps.get_model('market', 'MarketIndex')
            indices_qs = MarketIndex.objects.filter(
                is_active=True
            ).order_by('display_order')

            return [
                {
                    'name': idx.name,
                    'value': float(idx.value),
                    'change': float(idx.change),
                    'change_percent': float(idx.change_percent),
                    'updated_at': idx.updated_at,
                }
                for idx in indices_qs
            ]
        except (LookupError, Exception) as e:
            logger.warning(f"시장 지수 조회 실패: {e}")
            # 모델이 아직 없는 경우 빈 리스트 반환
            return []


# ============================================================
# 트렌딩 종목 뷰
# ============================================================

@extend_schema_view(
    get=extend_schema(
        tags=['market'],
        summary='트렌딩 종목 조회',
        description='현재 인기 있는 종목 목록을 조회합니다.',
    )
)
class TrendingStocksView(APIView):
    """트렌딩 종목 API"""

    permission_classes = [AllowAny]

    def get(self, request):
        """
        트렌딩 종목 목록 조회

        뉴스 언급 빈도, 거래량 등 기반으로
        현재 인기 있는 종목을 반환합니다.
        """
        try:
            limit = int(request.query_params.get('limit', 10))
        except (TypeError, ValueError):
            limit = 10
        limit = max(1, min(limit, 50))

        # 캐시 조회
        cache_key = trending_stocks_key(limit)
        cached = cache_get(cache_key)
        if cached is not None:
            return success_response(data=cached, request=request)

        trending_stocks = self._get_trending_stocks(limit)
        serializer = TrendingStockSerializer(trending_stocks, many=True)

        # 직렬화된 데이터를 캐싱 (Response 객체 대신)
        cache_set(cache_key, serializer.data, TTL_TRENDING_STOCKS)

        return success_response(
            data=serializer.data,
            request=request,
        )

    def _get_trending_stocks(self, limit: int) -> list:
        """트렌딩 종목 데이터 조회 (N+1 쿼리 방지)"""
        from django.db.models import Count, OuterRef, Subquery
        from django.db.models.functions import Coalesce

        Stock = _get_stock_model()
        StockPrice = _get_stock_price_model()

        if not Stock:
            return []

        try:
            # 기본 쿼리셋
            stocks_qs = Stock.objects.filter(is_active=True)

            # Subquery로 최신 시세 정보를 한 번에 가져옴 (N+1 방지)
            if StockPrice:
                latest_price_qs = StockPrice.objects.filter(
                    stock=OuterRef('pk')
                ).order_by('-recorded_at')
                stocks_qs = stocks_qs.annotate(
                    latest_price=Subquery(latest_price_qs.values('price')[:1]),
                    latest_change_percent=Subquery(latest_price_qs.values('change_percent')[:1]),
                    latest_volume=Subquery(latest_price_qs.values('volume')[:1]),
                )

            # 관련 기사 수를 annotate로 한 번에 집계 (N+1 방지)
            stocks_qs = stocks_qs.annotate(
                article_count=Count('article_stocks')
            ).order_by('-id')[:limit]

            trending = []
            for stock in stocks_qs:
                trending.append({
                    'id': stock.id,
                    'symbol': stock.symbol,
                    'name': stock.name,
                    'market': getattr(stock, 'market', ''),
                    'logo_url': getattr(stock, 'logo_url', ''),
                    'price': float(stock.latest_price or 0) if StockPrice else 0.0,
                    'change_percent': float(stock.latest_change_percent or 0) if StockPrice else 0.0,
                    'volume': stock.latest_volume or 0 if StockPrice else 0,
                    'related_article_count': stock.article_count,
                    'sentiment': 'neutral',
                })

            return trending

        except Exception as e:
            logger.warning(f"트렌딩 종목 조회 실패: {e}")
            return []


# ============================================================
# 종목 상세 뷰
# ============================================================

@extend_schema_view(
    get=extend_schema(
        tags=['market'],
        summary='종목 상세 조회',
        description='특정 종목의 상세 정보를 조회합니다.',
    )
)
class StockDetailView(APIView):
    """종목 상세 API"""

    permission_classes = [AllowAny]

    def get(self, request, symbol):
        """
        종목 상세 정보 조회

        종목 기본 정보, 현재 시세, 관련 기사, 시세 이력을 반환합니다.
        """
        Stock = _get_stock_model()
        StockPrice = _get_stock_price_model()

        if not Stock:
            raise ResourceNotFoundException(
                resource_type='종목', resource_id=symbol
            )

        # 종목 조회
        try:
            stock = Stock.objects.get(symbol=symbol)
        except Stock.DoesNotExist:
            raise ResourceNotFoundException(
                resource_type='종목', resource_id=symbol
            )

        # 기본 정보 구성
        stock_data = {
            'id': stock.id,
            'symbol': stock.symbol,
            'name': stock.name,
            'market': getattr(stock, 'market', ''),
            'logo_url': getattr(stock, 'logo_url', ''),
            'current_price': 0.0,
            'change_percent': 0.0,
            'volume': 0,
            'related_articles': [],
            'price_history': [],
        }

        # 최신 시세 조회
        if StockPrice:
            try:
                latest_price = StockPrice.objects.filter(
                    stock=stock
                ).order_by('-recorded_at').first()

                if latest_price:
                    stock_data['current_price'] = float(latest_price.price)
                    stock_data['change_percent'] = float(
                        latest_price.change_percent
                    )
                    stock_data['volume'] = latest_price.volume or 0
            except Exception:
                pass

            # 시세 이력 (최근 30건)
            try:
                price_history = StockPrice.objects.filter(
                    stock=stock
                ).order_by('-recorded_at')[:30]

                stock_data['price_history'] = [
                    {
                        'price': float(p.price),
                        'change_percent': float(p.change_percent),
                        'volume': p.volume or 0,
                        'recorded_at': p.recorded_at.isoformat(),
                    }
                    for p in price_history
                ]
            except Exception:
                pass

        # 관련 기사 조회
        try:
            from django.apps import apps
            ArticleStock = apps.get_model('market', 'ArticleStock')
            article_stocks = ArticleStock.objects.filter(
                stock=stock
            ).select_related('article').order_by(
                '-article__write_date'
            )[:10]

            stock_data['related_articles'] = [
                {
                    'id': as_.article.id,
                    'title': as_.article.title,
                    'write_date': (
                        as_.article.write_date.isoformat()
                        if as_.article.write_date else None
                    ),
                    'sentiment': getattr(as_, 'sentiment', 'neutral'),
                    'relevance_score': float(
                        getattr(as_, 'relevance_score', 0)
                    ),
                }
                for as_ in article_stocks
            ]
        except (LookupError, Exception) as e:
            logger.warning(f"관련 기사 조회 실패: {e}")

        serializer = StockDetailSerializer(stock_data)

        return success_response(
            data=serializer.data,
            request=request,
        )
