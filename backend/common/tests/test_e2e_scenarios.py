"""통합 E2E 시나리오 테스트

주요 사용자 시나리오를 엔드투엔드로 검증한다.
실제 API 엔드포인트를 호출하여 프론트-백 데이터 흐름을 확인한다.
"""

from django.test import TestCase
from rest_framework.test import APIClient

from accounts.factories import UserFactory
from articles.factories import (
    ArticleFactory,
    ArticleKeywordFactory,
    CategoryFactory,
    KeywordFactory,
    SourceFactory,
)


# ============================================================
# 시나리오 1: 회원가입 → 로그인 → 기사 탐색 → 좋아요 → 추천 확인
# ============================================================


class ArticleBrowseAndLikeScenarioTest(TestCase):
    """회원가입/로그인 후 기사를 탐색하고 좋아요를 누르는 시나리오"""

    @classmethod
    def setUpTestData(cls):
        """테스트 데이터 준비"""
        cls.category = CategoryFactory(code="economy", name="경제")
        cls.source = SourceFactory()
        cls.articles = []
        for i in range(5):
            article = ArticleFactory(
                category=cls.category,
                source=cls.source,
                view_count=i * 10,
            )
            kw = KeywordFactory(name=f"경제키워드{i}")
            ArticleKeywordFactory(article=article, keyword=kw)
            cls.articles.append(article)

    def setUp(self):
        self.client = APIClient()

    def test_전체_시나리오_로그인_기사조회_좋아요(self):
        """로그인 → 기사 목록 → 기사 상세 → 좋아요 → 좋아요 확인"""
        # 1단계: 사용자 생성 및 로그인
        user = UserFactory(email="e2e@test.com")
        user.set_password("TestPassword123!")
        user.save()

        res = self.client.post("/api/v1/auth/login", {
            "email": "e2e@test.com",
            "password": "TestPassword123!",
        })
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertTrue(data["success"])
        access_token = data["data"]["tokens"]["access_token"]
        self.assertIsNotNone(access_token)

        # 2단계: 인증 헤더로 기사 목록 조회
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token}")
        res = self.client.get("/api/v1/articles/", {"page_size": 5})
        self.assertEqual(res.status_code, 200)
        articles_data = res.json()["data"]
        self.assertGreater(len(articles_data), 0)

        # 3단계: 첫 번째 기사 상세 조회
        first_article_id = articles_data[0]["id"]
        res = self.client.get(f"/api/v1/articles/{first_article_id}")
        self.assertEqual(res.status_code, 200)
        detail = res.json()["data"]
        self.assertEqual(detail["id"], first_article_id)
        self.assertIn("attributes", detail)
        self.assertIn("content", detail["attributes"])

        # 4단계: 기사에 좋아요
        res = self.client.post(f"/api/v1/articles/{first_article_id}/like")
        self.assertEqual(res.status_code, 200)
        like_data = res.json()["data"]
        self.assertTrue(like_data["is_liked"])
        self.assertGreater(like_data["like_count"], 0)

        # 5단계: 좋아요 상태 확인
        res = self.client.get(f"/api/v1/articles/{first_article_id}/like")
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.json()["data"]["is_liked"])

        # 6단계: 좋아요 취소
        res = self.client.delete(f"/api/v1/articles/{first_article_id}/like")
        self.assertEqual(res.status_code, 200)
        self.assertFalse(res.json()["data"]["is_liked"])

    def test_기사_목록_페이지네이션_및_정렬(self):
        """기사 목록 페이지네이션과 정렬이 올바르게 동작한다"""
        # 최신순 조회
        res = self.client.get("/api/v1/articles/", {"sort": "latest", "page_size": 3})
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertIn("pagination", body)
        self.assertEqual(body["pagination"]["per_page"], 3)
        self.assertEqual(len(body["data"]), 3)

        # 인기순 조회
        res = self.client.get("/api/v1/articles/", {"sort": "popular", "page_size": 3})
        self.assertEqual(res.status_code, 200)
        popular_data = res.json()["data"]
        self.assertEqual(len(popular_data), 3)

    def test_카테고리_필터_조회(self):
        """카테고리 필터가 올바르게 동작한다"""
        res = self.client.get("/api/v1/articles/", {"category": "economy"})
        self.assertEqual(res.status_code, 200)
        data = res.json()["data"]
        for article in data:
            category = article["relationships"]["category"]
            self.assertEqual(category["code"], "economy")


# ============================================================
# 시나리오 2: 로그인 → AI 검색 → 세션 이력 확인
# ============================================================


class ChatSessionScenarioTest(TestCase):
    """AI 검색 및 채팅 세션 관리 시나리오"""

    @classmethod
    def setUpTestData(cls):
        cls.user = UserFactory()

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def test_채팅_세션_생성_및_조회_삭제(self):
        """채팅 세션 생성 → 목록 조회 → 상세 조회 → 삭제"""
        from chat.models import ChatMessage, ChatSession

        # 1단계: 세션 직접 생성 (SSE 스트리밍 대신)
        session = ChatSession.objects.create(
            user=self.user,
            title="테스트 검색 세션",
        )
        ChatMessage.objects.create(
            session=session,
            role="user",
            content="오늘 경제 뉴스 요약해줘",
        )
        ChatMessage.objects.create(
            session=session,
            role="assistant",
            content="오늘 경제 뉴스는...",
        )

        # 2단계: 세션 목록 조회
        res = self.client.get("/api/v1/chat/sessions")
        self.assertEqual(res.status_code, 200)
        sessions = res.json()["data"]
        self.assertEqual(len(sessions), 1)
        self.assertEqual(sessions[0]["title"], "테스트 검색 세션")

        # 3단계: 세션 상세 조회 (메시지 포함)
        res = self.client.get(f"/api/v1/chat/sessions/{session.id}")
        self.assertEqual(res.status_code, 200)
        detail = res.json()["data"]
        self.assertIn("messages", detail)
        self.assertEqual(len(detail["messages"]), 2)

        # 4단계: 세션 삭제
        res = self.client.delete(f"/api/v1/chat/sessions/{session.id}/delete")
        self.assertEqual(res.status_code, 200)

        # 5단계: 삭제 후 목록에서 제외 확인
        res = self.client.get("/api/v1/chat/sessions")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(res.json()["data"]), 0)


# ============================================================
# 시나리오 3: 로그인 → 대시보드 → 카테고리/키워드 선호도 확인
# ============================================================


class DashboardScenarioTest(TestCase):
    """대시보드 데이터 확인 시나리오"""

    @classmethod
    def setUpTestData(cls):
        cls.user = UserFactory()
        cls.category = CategoryFactory(code="tech", name="기술")
        # 기사 생성 및 좋아요
        for i in range(3):
            article = ArticleFactory(category=cls.category)
            kw = KeywordFactory(name=f"AI{i}")
            ArticleKeywordFactory(article=article, keyword=kw)
            from articles.models import UserArticleInteraction
            UserArticleInteraction.objects.create(
                user=cls.user, article=article, interaction_type="like"
            )
            UserArticleInteraction.objects.create(
                user=cls.user, article=article, interaction_type="read"
            )

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def test_대시보드_선호도_데이터(self):
        """대시보드에서 카테고리/키워드 선호도가 표시된다"""
        res = self.client.get("/api/v1/dashboard/")
        self.assertEqual(res.status_code, 200)
        data = res.json()["data"]

        # 카테고리 선호도 확인
        self.assertIn("category_preferences", data)

        # 키워드 선호도 확인
        self.assertIn("keyword_preferences", data)

        # 좋아요 기사 확인
        self.assertIn("liked_articles", data)

        # 채팅 통계 확인
        self.assertIn("chat_stats", data)
        self.assertEqual(data["chat_stats"]["total_sessions"], 0)

    def test_대시보드_통계(self):
        """대시보드 통계가 올바르게 반환된다"""
        res = self.client.get("/api/v1/dashboard/stats")
        self.assertEqual(res.status_code, 200)
        stats = res.json()["data"]

        self.assertEqual(stats["total_liked"], 3)
        self.assertGreaterEqual(stats["total_read"], 3)
        self.assertIsNotNone(stats["top_category"])


# ============================================================
# 시나리오 4: 비로그인 → 기사 목록 → 검색 → 상세 보기
# ============================================================


class AnonymousUserScenarioTest(TestCase):
    """비로그인 사용자 기사 탐색 시나리오"""

    @classmethod
    def setUpTestData(cls):
        cls.category = CategoryFactory(code="sports", name="스포츠")
        cls.source = SourceFactory()
        cls.articles = []
        for i in range(5):
            article = ArticleFactory(
                category=cls.category,
                source=cls.source,
                title=f"스포츠 뉴스 {i}",
                view_count=100 - i * 10,
            )
            cls.articles.append(article)

    def setUp(self):
        self.client = APIClient()

    def test_비로그인_기사_목록_조회(self):
        """비로그인 사용자도 기사 목록을 조회할 수 있다"""
        res = self.client.get("/api/v1/articles/")
        self.assertEqual(res.status_code, 200)
        data = res.json()["data"]
        self.assertGreater(len(data), 0)

        # 좋아요 상태는 항상 False
        for article in data:
            self.assertFalse(article["attributes"]["is_liked"])

    def test_비로그인_기사_상세_조회(self):
        """비로그인 사용자도 기사 상세를 조회할 수 있다"""
        article = self.articles[0]
        original_view_count = article.view_count

        res = self.client.get(f"/api/v1/articles/{article.id}")
        self.assertEqual(res.status_code, 200)
        detail = res.json()["data"]
        self.assertEqual(detail["attributes"]["title"], article.title)
        # 조회수 증가 확인
        self.assertEqual(
            detail["attributes"]["view_count"], original_view_count + 1
        )

    def test_비로그인_인증필요_엔드포인트_차단(self):
        """비로그인 사용자가 인증 필요 엔드포인트에 접근하면 401이다"""
        protected = [
            ("/api/v1/dashboard/", "GET"),
            ("/api/v1/chat/sessions", "GET"),
            ("/api/v1/auth/logout", "POST"),
        ]
        for url, method in protected:
            if method == "GET":
                res = self.client.get(url)
            else:
                res = self.client.post(url)
            self.assertEqual(
                res.status_code, 401,
                f"{method} {url}에서 401이 아닌 {res.status_code} 반환"
            )

    def test_비로그인_좋아요_차단(self):
        """비로그인 사용자가 좋아요를 시도하면 401이다"""
        article_id = self.articles[0].id
        res = self.client.post(f"/api/v1/articles/{article_id}/like")
        self.assertEqual(res.status_code, 401)


# ============================================================
# 시나리오 5: 로그인 → 마켓 정보 → 관련 기사 확인
# ============================================================


class MarketDataScenarioTest(TestCase):
    """마켓 정보 조회 시나리오"""

    @classmethod
    def setUpTestData(cls):
        from django.core.cache import cache
        cache.clear()
        from django.utils import timezone as tz
        from market.models import ArticleStock, MarketIndex, Stock, StockPrice

        # 시장 지수 데이터
        MarketIndex.objects.create(
            name="KOSPI", value=2500.50, change=15.30,
            change_percent=0.62, display_order=1, is_active=True,
        )
        MarketIndex.objects.create(
            name="KOSDAQ", value=850.20, change=-3.10,
            change_percent=-0.36, display_order=2, is_active=True,
        )

        # 종목 + 시세 데이터
        cls.stock = Stock.objects.create(
            symbol="005930", name="삼성전자",
            market="KOSPI", is_active=True,
        )
        StockPrice.objects.create(
            stock=cls.stock, price=65000, change_percent=1.56,
            volume=15000000, recorded_at=tz.now(),
        )

        # 기사-종목 연결
        cls.article = ArticleFactory(title="삼성전자 실적 발표")
        ArticleStock.objects.create(
            stock=cls.stock, article=cls.article,
            relevance_score=0.95, sentiment="positive",
        )

    def setUp(self):
        from django.core.cache import cache
        cache.clear()
        self.client = APIClient()

    def test_시장_지수_조회(self):
        """시장 지수가 올바르게 반환된다"""
        res = self.client.get("/api/v1/market/indices")
        self.assertEqual(res.status_code, 200)
        data = res.json()["data"]
        self.assertEqual(len(data), 2)

        # KOSPI 확인
        kospi = next(idx for idx in data if idx["name"] == "KOSPI")
        self.assertAlmostEqual(kospi["value"], 2500.50, places=1)
        self.assertAlmostEqual(kospi["change_percent"], 0.62, places=2)

    def test_트렌딩_종목_조회(self):
        """트렌딩 종목이 시세 및 기사 수와 함께 반환된다"""
        res = self.client.get("/api/v1/market/trending")
        self.assertEqual(res.status_code, 200)
        data = res.json()["data"]
        self.assertGreater(len(data), 0)

        # 삼성전자 확인
        samsung = data[0]
        self.assertEqual(samsung["symbol"], "005930")
        self.assertEqual(samsung["price"], 65000.0)
        self.assertEqual(samsung["related_article_count"], 1)

    def test_종목_상세_관련_기사(self):
        """종목 상세에서 관련 기사가 표시된다"""
        res = self.client.get("/api/v1/market/stocks/005930")
        self.assertEqual(res.status_code, 200)
        data = res.json()["data"]
        self.assertEqual(data["symbol"], "005930")
        self.assertEqual(data["name"], "삼성전자")
        self.assertGreater(len(data["related_articles"]), 0)
        self.assertEqual(
            data["related_articles"][0]["title"], "삼성전자 실적 발표"
        )

    def test_시장_지수_마켓_기사_데이터_흐름(self):
        """시장 지수 → 트렌딩 종목 → 종목 상세의 전체 흐름이 동작한다"""
        # 1단계: 시장 지수 조회
        res = self.client.get("/api/v1/market/indices")
        self.assertEqual(res.status_code, 200)
        self.assertGreater(len(res.json()["data"]), 0)

        # 2단계: 트렌딩 종목 조회
        res = self.client.get("/api/v1/market/trending", {"limit": 5})
        self.assertEqual(res.status_code, 200)
        stocks = res.json()["data"]
        self.assertGreater(len(stocks), 0)

        # 3단계: 트렌딩 종목의 심볼로 상세 조회
        symbol = stocks[0]["symbol"]
        res = self.client.get(f"/api/v1/market/stocks/{symbol}")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["data"]["symbol"], symbol)
