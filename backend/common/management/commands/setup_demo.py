"""데모 환경 설정 커맨드

풍부한 데모 데이터를 생성하여 최종 발표를 위한 환경을 준비한다.

사용법:
    python manage.py setup_demo              # 데모 데이터 생성
    python manage.py setup_demo --reset      # 기존 데이터 삭제 후 재생성
    python manage.py setup_demo --dry-run    # 실제 생성 없이 계획만 표시
"""

import random
from datetime import timedelta

from django.apps import apps
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone

User = get_user_model()

# ============================================================
# 데모 데이터 정의
# ============================================================

DEMO_CATEGORIES = [
    ("economy", "경제"),
    ("IT_science", "IT_과학"),
    ("politics", "정치"),
    ("society", "사회일반"),
    ("sports", "스포츠"),
    ("culture", "문화"),
    ("world", "국제"),
    ("industry", "산업"),
]

DEMO_SOURCES = [
    ("한국경제", "hankyung.com"),
    ("매일경제", "mk.co.kr"),
    ("조선일보", "chosun.com"),
    ("중앙일보", "joongang.co.kr"),
    ("연합뉴스", "yna.co.kr"),
    ("KBS뉴스", "news.kbs.co.kr"),
]

DEMO_KEYWORDS = [
    "AI", "반도체", "금리", "환율", "테슬라", "삼성전자",
    "챗GPT", "비트코인", "부동산", "인플레이션", "로봇",
    "자율주행", "클라우드", "ESG", "스타트업",
]

DEMO_STOCKS = [
    ("005930", "삼성전자", "KOSPI"),
    ("000660", "SK하이닉스", "KOSPI"),
    ("035720", "카카오", "KOSPI"),
    ("035420", "NAVER", "KOSPI"),
    ("373220", "LG에너지솔루션", "KOSPI"),
    ("006400", "삼성SDI", "KOSPI"),
    ("005380", "현대자동차", "KOSPI"),
    ("247540", "에코프로비엠", "KOSDAQ"),
]

DEMO_MARKET_INDICES = [
    ("KOSPI", 2534.70, 18.50, 0.74),
    ("KOSDAQ", 862.35, -5.20, -0.60),
    ("S&P 500", 5021.84, 42.30, 0.85),
    ("NASDAQ", 15990.66, 185.44, 1.17),
]

DEMO_ARTICLE_TITLES = {
    "economy": [
        "한국은행, 기준금리 동결 결정… 시장 영향 분석",
        "원·달러 환율 1,350원 돌파, 수출기업 영향은?",
        "소비자물가 3% 돌파, 인플레이션 우려 확산",
        "2026 상반기 경제 전망: 성장률 하향 조정 배경",
        "미·중 무역갈등 재점화, 한국 경제 영향은?",
    ],
    "IT_science": [
        "AI 반도체 전쟁 본격화… 삼성·TSMC 경쟁 심화",
        "오픈AI, GPT-5 공개 임박… 달라지는 3가지",
        "국내 클라우드 시장 20조 돌파, 주요 플레이어 분석",
        "자율주행 4단계 허용, 국내 기업 대응 전략",
        "양자컴퓨팅 상용화 1년 앞으로, 준비 상황은?",
    ],
    "politics": [
        "국회 AI 규제 법안 발의, 주요 내용 정리",
        "정부, 반도체 산업 지원 확대 방안 발표",
        "디지털 원화 시범사업 확대, 금융권 변화는?",
    ],
    "society": [
        "MZ세대 투자 트렌드, 주식에서 대체자산으로",
        "리모트 워크 3년, 달라진 업무 문화 보고서",
    ],
    "sports": [
        "KBO 시즌 개막전 분석: 올해 우승 후보는?",
        "손흥민, EPL 시즌 최다 골 기록 경신",
    ],
    "culture": [
        "넷플릭스 한국 오리지널 시리즈 글로벌 흥행",
        "K-팝 시장 규모 10조 돌파, 성장 동력 분석",
    ],
    "world": [
        "미국 연준 금리 인하 시사, 글로벌 시장 반응",
        "유럽 AI 규제법 시행 1년, 산업계 평가는?",
    ],
    "industry": [
        "2차전지 양극재 기술 경쟁, 주요 기업 전략",
        "글로벌 로봇 시장 100조 돌파 전망",
    ],
}


class Command(BaseCommand):
    help = "데모 환경을 위한 풍부한 시드 데이터를 생성한다"

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset", action="store_true",
            help="기존 데모 데이터를 삭제하고 재생성한다",
        )
        parser.add_argument(
            "--dry-run", action="store_true",
            help="실제 생성 없이 계획만 표시한다",
        )

    def handle(self, *args, **options):
        dry_run = options["dry_run"]
        reset = options["reset"]

        if dry_run:
            self.stdout.write(self.style.WARNING("=== DRY RUN 모드 ==="))

        if reset and not dry_run:
            self._reset_demo_data()

        # 모델 로드
        Category = apps.get_model("articles", "Category")
        Source = apps.get_model("articles", "Source")
        Article = apps.get_model("articles", "Article")
        Keyword = apps.get_model("articles", "Keyword")
        ArticleKeyword = apps.get_model("articles", "ArticleKeyword")
        Stock = apps.get_model("market", "Stock")
        StockPrice = apps.get_model("market", "StockPrice")
        ArticleStock = apps.get_model("market", "ArticleStock")
        MarketIndex = apps.get_model("market", "MarketIndex")
        ChatSession = apps.get_model("chat", "ChatSession")
        ChatMessage = apps.get_model("chat", "ChatMessage")
        Interaction = apps.get_model("articles", "UserArticleInteraction")

        stats = {}

        # 1. 카테고리 생성
        categories = {}
        for i, (code, name) in enumerate(DEMO_CATEGORIES):
            if not dry_run:
                cat, _ = Category.objects.get_or_create(
                    code=code, defaults={"name": name, "display_order": i}
                )
                categories[code] = cat
        stats["카테고리"] = len(DEMO_CATEGORIES)
        self.stdout.write(f"  카테고리 {len(DEMO_CATEGORIES)}개 준비")

        # 2. 출처 생성
        sources = []
        for name, domain in DEMO_SOURCES:
            if not dry_run:
                src, _ = Source.objects.get_or_create(
                    name=name, defaults={"domain": domain}
                )
                sources.append(src)
        stats["뉴스출처"] = len(DEMO_SOURCES)
        self.stdout.write(f"  뉴스출처 {len(DEMO_SOURCES)}개 준비")

        # 3. 키워드 생성
        keywords = {}
        for kw_name in DEMO_KEYWORDS:
            if not dry_run:
                kw, _ = Keyword.objects.get_or_create(
                    name=kw_name, defaults={"count": random.randint(10, 500)}
                )
                keywords[kw_name] = kw
        stats["키워드"] = len(DEMO_KEYWORDS)
        self.stdout.write(f"  키워드 {len(DEMO_KEYWORDS)}개 준비")

        # 4. 기사 생성
        now = timezone.now()
        articles = []
        article_count = 0
        for cat_code, titles in DEMO_ARTICLE_TITLES.items():
            for j, title in enumerate(titles):
                if not dry_run:
                    article, created = Article.objects.get_or_create(
                        title=title,
                        defaults={
                            "category": categories[cat_code],
                            "source": random.choice(sources),
                            "writer": f"기자{random.randint(1, 20)}",
                            "write_date": now - timedelta(hours=random.randint(1, 168)),
                            "content": f"{title}\n\n상세 기사 본문입니다. "
                                       f"이 기사는 {categories[cat_code].name} 카테고리에 속합니다.",
                            "summary": f"{title} - 핵심 요약",
                            "url": f"https://news.example.com/{cat_code}/{j}",
                            "image_url": f"https://placehold.co/640x360?text={cat_code}",
                            "view_count": random.randint(50, 5000),
                            "like_count": random.randint(0, 100),
                        },
                    )
                    articles.append(article)
                    if created:
                        # 기사-키워드 연결 (2~4개)
                        kw_sample = random.sample(
                            DEMO_KEYWORDS, min(random.randint(2, 4), len(DEMO_KEYWORDS))
                        )
                        for kw_name in kw_sample:
                            ArticleKeyword.objects.get_or_create(
                                article=article,
                                keyword=keywords[kw_name],
                                defaults={"relevance_score": round(random.uniform(0.5, 1.0), 4)},
                            )
                article_count += 1
        stats["기사"] = article_count
        self.stdout.write(f"  기사 {article_count}개 준비")

        # 5. 종목 + 시세 생성
        stocks = []
        for symbol, name, market in DEMO_STOCKS:
            if not dry_run:
                stock, _ = Stock.objects.get_or_create(
                    symbol=symbol,
                    defaults={"name": name, "market": market, "is_active": True},
                )
                stocks.append(stock)
                # 시세 데이터 (최근 7일, 매일 1건)
                base_price = random.randint(30000, 300000)
                for d in range(7):
                    recorded = now - timedelta(days=d, hours=random.randint(0, 8))
                    price = base_price + random.randint(-5000, 5000)
                    StockPrice.objects.get_or_create(
                        stock=stock,
                        recorded_at=recorded,
                        defaults={
                            "price": price,
                            "change_percent": round(random.uniform(-3.0, 3.0), 4),
                            "volume": random.randint(100000, 30000000),
                        },
                    )
        stats["종목"] = len(DEMO_STOCKS)
        self.stdout.write(f"  종목 {len(DEMO_STOCKS)}개 + 시세 준비")

        # 6. 기사-종목 연결
        link_count = 0
        if not dry_run and articles and stocks:
            for article in articles[:15]:
                stock = random.choice(stocks)
                _, created = ArticleStock.objects.get_or_create(
                    article=article,
                    stock=stock,
                    defaults={
                        "relevance_score": round(random.uniform(0.6, 1.0), 4),
                        "sentiment": random.choice(["positive", "negative", "neutral"]),
                        "sentiment_score": round(random.uniform(0.3, 0.9), 4),
                    },
                )
                if created:
                    link_count += 1
        stats["기사-종목 연결"] = link_count
        self.stdout.write(f"  기사-종목 연결 {link_count}개 생성")

        # 7. 시장 지수 생성
        for name, value, change, change_pct in DEMO_MARKET_INDICES:
            if not dry_run:
                MarketIndex.objects.update_or_create(
                    name=name,
                    defaults={
                        "value": value,
                        "change": change,
                        "change_percent": change_pct,
                        "display_order": DEMO_MARKET_INDICES.index(
                            (name, value, change, change_pct)
                        ),
                        "is_active": True,
                    },
                )
        stats["시장지수"] = len(DEMO_MARKET_INDICES)
        self.stdout.write(f"  시장 지수 {len(DEMO_MARKET_INDICES)}개 준비")

        # 8. 데모 사용자 생성
        if not dry_run:
            demo_user, created = User.objects.get_or_create(
                email="demo@aninews.kr",
                defaults={
                    "username": "데모사용자",
                    "is_active": True,
                },
            )
            if created:
                demo_user.set_password("Demo1234!")
                demo_user.save()
                self.stdout.write("  데모 사용자 생성 (demo@aninews.kr / Demo1234!)")
            else:
                self.stdout.write("  데모 사용자 이미 존재")

            # 데모 사용자 인터랙션 생성
            interaction_count = 0
            for article in articles[:10]:
                _, created = Interaction.objects.get_or_create(
                    user=demo_user,
                    article=article,
                    interaction_type="read",
                )
                if created:
                    interaction_count += 1
            for article in articles[:5]:
                _, created = Interaction.objects.get_or_create(
                    user=demo_user,
                    article=article,
                    interaction_type="like",
                )
                if created:
                    interaction_count += 1
            stats["사용자 인터랙션"] = interaction_count
            self.stdout.write(f"  인터랙션 {interaction_count}건 생성")

            # 데모 채팅 세션 생성
            session, created = ChatSession.objects.get_or_create(
                user=demo_user,
                title="오늘의 경제 뉴스 요약",
            )
            if created:
                ChatMessage.objects.create(
                    session=session, role="user",
                    content="오늘 경제 뉴스 중 가장 중요한 것은?",
                )
                ChatMessage.objects.create(
                    session=session, role="assistant",
                    content="오늘 가장 주목할 경제 뉴스는 한국은행의 기준금리 동결 결정입니다. "
                            "시장에서는 올해 하반기 금리 인하 가능성을 높게 보고 있습니다.",
                )
                self.stdout.write("  데모 채팅 세션 생성")

        # 요약 출력
        self.stdout.write("")
        self.stdout.write(self.style.SUCCESS("=" * 50))
        self.stdout.write(self.style.SUCCESS("데모 환경 설정 완료!"))
        for key, count in stats.items():
            self.stdout.write(f"  {key}: {count}건")
        if not dry_run:
            self.stdout.write("")
            self.stdout.write(self.style.SUCCESS("데모 계정: demo@aninews.kr / Demo1234!"))
        self.stdout.write(self.style.SUCCESS("=" * 50))

    def _reset_demo_data(self):
        """데모 데이터 초기화"""
        self.stdout.write(self.style.WARNING("데모 데이터 초기화 중..."))

        model_order = [
            ("chat", "ChatMessage"),
            ("chat", "ChatSession"),
            ("articles", "UserArticleInteraction"),
            ("market", "ArticleStock"),
            ("market", "StockPrice"),
            ("market", "Stock"),
            ("market", "MarketIndex"),
            ("articles", "ArticleKeyword"),
            ("articles", "Article"),
            ("articles", "Keyword"),
            ("articles", "Source"),
            ("articles", "Category"),
        ]

        for app_label, model_name in model_order:
            try:
                model = apps.get_model(app_label, model_name)
                count = model.objects.count()
                if count > 0:
                    model.objects.all().delete()
                    self.stdout.write(f"  {model_name}: {count}건 삭제")
            except Exception as e:
                self.stdout.write(self.style.WARNING(f"  {model_name}: 삭제 실패 ({e})"))

        # 데모 사용자 삭제
        try:
            User.objects.filter(email="demo@aninews.kr").delete()
            self.stdout.write("  데모 사용자 삭제")
        except Exception:
            pass

        self.stdout.write(self.style.SUCCESS("  초기화 완료"))
