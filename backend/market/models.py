from django.db import models


# ============================================================
# 0. MarketIndex - 시장 지수
# ============================================================
class MarketIndex(models.Model):
    """시장 지수 모델 (KOSPI, KOSDAQ 등)"""

    # 지수 이름
    name = models.CharField('지수명', max_length=50, unique=True)
    # 현재 지수 값
    value = models.DecimalField('현재 값', max_digits=15, decimal_places=2, default=0)
    # 전일 대비 변동
    change = models.DecimalField('변동 값', max_digits=15, decimal_places=2, default=0)
    # 전일 대비 변동률 (%)
    change_percent = models.DecimalField(
        '변동률', max_digits=8, decimal_places=4, default=0
    )
    # 화면 표시 순서
    display_order = models.IntegerField('표시 순서', default=0)
    # 활성화 여부
    is_active = models.BooleanField('활성화 여부', default=True)
    # 최종 갱신 시각
    updated_at = models.DateTimeField('갱신 시각', auto_now=True)
    created_at = models.DateTimeField('생성일시', auto_now_add=True)

    class Meta:
        db_table = 'mynews_marketindex'
        ordering = ['display_order']
        verbose_name = '시장 지수'
        verbose_name_plural = '시장 지수 목록'

    def __str__(self):
        return f"{self.name}: {self.value}"


# ============================================================
# 1. Stock - 종목 정보
# ============================================================
class Stock(models.Model):
    """주식/지수 종목 모델"""

    MARKET_CHOICES = [
        ('KOSPI', '코스피'),
        ('KOSDAQ', '코스닥'),
        ('NASDAQ', '나스닥'),
        ('NYSE', '뉴욕증권거래소'),
        ('INDEX', '지수'),
    ]

    # 종목 코드 (예: '005930', 'AAPL')
    symbol = models.CharField('종목 코드', max_length=20, unique=True)
    # 종목 이름
    name = models.CharField('종목명', max_length=100)
    # 상장 시장
    market = models.CharField(
        '시장', max_length=50, choices=MARKET_CHOICES
    )
    # 종목 로고 이미지 URL
    logo_url = models.CharField(
        '로고 URL', max_length=500, blank=True, default=''
    )
    # 활성화 여부
    is_active = models.BooleanField('활성화 여부', default=True)
    created_at = models.DateTimeField('생성일시', auto_now_add=True)

    class Meta:
        db_table = 'mynews_stock'
        verbose_name = '종목'
        verbose_name_plural = '종목 목록'

    def __str__(self):
        return f"{self.name} ({self.symbol})"


# ============================================================
# 2. StockPrice - 종목 시세 기록
# ============================================================
class StockPrice(models.Model):
    """종목 시세 기록 모델"""

    # 시세를 기록할 종목
    stock = models.ForeignKey(
        Stock,
        on_delete=models.CASCADE,
        related_name='prices',
    )
    # 현재가
    price = models.DecimalField('현재가', max_digits=15, decimal_places=2)
    # 등락률 (%)
    change_percent = models.DecimalField(
        '등락률', max_digits=8, decimal_places=4
    )
    # 거래량
    volume = models.BigIntegerField('거래량', null=True, blank=True)
    # 시세 기록 시점
    recorded_at = models.DateTimeField('기록 시점')

    class Meta:
        db_table = 'mynews_stockprice'
        ordering = ['-recorded_at']
        verbose_name = '종목 시세'
        verbose_name_plural = '종목 시세 목록'

    def __str__(self):
        return f"{self.stock.name} - {self.price} ({self.recorded_at})"


# ============================================================
# 3. ArticleStock - 기사-종목 연결
# ============================================================
class ArticleStock(models.Model):
    """기사-종목 연결 모델 (감성 분석 포함)"""

    SENTIMENT_CHOICES = [
        ('positive', '긍정'),
        ('negative', '부정'),
        ('neutral', '중립'),
    ]

    # 연결된 기사
    article = models.ForeignKey(
        'articles.Article',
        on_delete=models.CASCADE,
        related_name='article_stocks',
    )
    # 연결된 종목
    stock = models.ForeignKey(
        Stock,
        on_delete=models.CASCADE,
        related_name='article_stocks',
    )
    # 기사-종목 관련도 점수 (0~1)
    relevance_score = models.DecimalField(
        '관련도 점수', max_digits=5, decimal_places=4, default=1.0
    )
    # 기사의 해당 종목에 대한 감성 (긍정/부정/중립)
    sentiment = models.CharField(
        '감성', max_length=20, choices=SENTIMENT_CHOICES,
        blank=True, default='',
    )
    # 감성 분석 점수 (0~1)
    sentiment_score = models.DecimalField(
        '감성 점수', max_digits=5, decimal_places=4, null=True, blank=True
    )
    created_at = models.DateTimeField('생성일시', auto_now_add=True)

    class Meta:
        db_table = 'mynews_articlestock'
        unique_together = ['article', 'stock']
        verbose_name = '기사-종목'
        verbose_name_plural = '기사-종목 목록'

    def __str__(self):
        return f"{self.article.title} - {self.stock.name}"
