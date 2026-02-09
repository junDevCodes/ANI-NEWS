"""
market 앱 시리얼라이저 모듈

시장 지수, 트렌딩 종목, 종목 상세 시리얼라이저를 정의합니다.
"""

from rest_framework import serializers


# ============================================================
# 시장 지수 시리얼라이저
# ============================================================

class MarketIndexSerializer(serializers.Serializer):
    """시장 지수 시리얼라이저 (KOSPI, KOSDAQ 등)"""

    name = serializers.CharField(
        help_text='지수명 (예: KOSPI, KOSDAQ, S&P 500)',
    )
    value = serializers.FloatField(
        help_text='현재 지수 값',
    )
    change = serializers.FloatField(
        help_text='전일 대비 변동 값',
    )
    change_percent = serializers.FloatField(
        help_text='전일 대비 변동률 (%)',
    )
    updated_at = serializers.DateTimeField(
        help_text='최종 갱신 시각',
        allow_null=True,
        required=False,
    )


# ============================================================
# 트렌딩 종목 시리얼라이저
# ============================================================

class TrendingStockSerializer(serializers.Serializer):
    """트렌딩(인기) 종목 시리얼라이저"""

    id = serializers.IntegerField(read_only=True)
    symbol = serializers.CharField(
        help_text='종목 코드 (예: 005930, AAPL)',
    )
    name = serializers.CharField(
        help_text='종목명',
    )
    market = serializers.CharField(
        help_text='시장 구분 (KOSPI, KOSDAQ, NASDAQ 등)',
        required=False,
        default='',
    )
    price = serializers.FloatField(
        help_text='현재가',
    )
    change_percent = serializers.FloatField(
        help_text='전일 대비 등락률 (%)',
    )
    volume = serializers.IntegerField(
        help_text='거래량',
        required=False,
        default=0,
    )
    logo_url = serializers.CharField(
        help_text='기업 로고 URL',
        allow_null=True,
        allow_blank=True,
        required=False,
    )
    # 뉴스 관련 정보
    related_article_count = serializers.IntegerField(
        help_text='관련 기사 수',
        required=False,
        default=0,
    )
    sentiment = serializers.CharField(
        help_text='전체 감성 (positive/negative/neutral)',
        required=False,
        default='neutral',
    )


# ============================================================
# 종목 상세 시리얼라이저
# ============================================================

class StockDetailSerializer(serializers.Serializer):
    """종목 상세 정보 시리얼라이저"""

    id = serializers.IntegerField(read_only=True)
    symbol = serializers.CharField(help_text='종목 코드')
    name = serializers.CharField(help_text='종목명')
    market = serializers.CharField(
        help_text='시장 구분',
        required=False,
        default='',
    )
    logo_url = serializers.CharField(
        help_text='기업 로고 URL',
        allow_null=True,
        required=False,
    )

    # 현재 시세 정보
    current_price = serializers.FloatField(
        help_text='현재가',
        required=False,
        default=0.0,
    )
    change_percent = serializers.FloatField(
        help_text='전일 대비 등락률 (%)',
        required=False,
        default=0.0,
    )
    volume = serializers.IntegerField(
        help_text='거래량',
        required=False,
        default=0,
    )

    # 관련 기사 정보
    related_articles = serializers.ListField(
        child=serializers.DictField(),
        help_text='관련 기사 리스트',
        required=False,
        default=[],
    )

    # 시세 이력
    price_history = serializers.ListField(
        child=serializers.DictField(),
        help_text='최근 시세 이력',
        required=False,
        default=[],
    )
