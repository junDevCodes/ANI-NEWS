"""API 계약 검증 테스트

프론트엔드 TypeScript 인터페이스와 백엔드 API 응답 구조의 일치를 검증한다.
각 API 엔드포인트를 실제로 호출하여 응답 필드를 확인한다.

프론트엔드 타입 참조: frontend/src/types/index.ts
URL 패턴 참조: 모든 엔드포인트는 trailing slash 없음 (articles/ 목록 제외)
"""

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.factories import UserFactory
from articles.factories import (
    ArticleFactory,
    ArticleKeywordFactory,
    CategoryFactory,
    KeywordFactory,
    SourceFactory,
    UserArticleInteractionFactory,
)
from chat.factories import ChatMessageFactory, ChatSessionFactory
from market.factories import (
    ArticleStockFactory,
    MarketIndexFactory,
    StockFactory,
    StockPriceFactory,
)


# ============================================================
# 공통 응답 구조 검증 헬퍼
# ============================================================


def assert_success_envelope(test_case, data):
    """success_response 포맷을 검증한다

    기대 형식:
    {
        "success": true,
        "data": {...},
        "message": "...",
        "meta": { "request_id": "...", "timestamp": "..." }
    }
    """
    test_case.assertIn("success", data)
    test_case.assertTrue(data["success"])
    test_case.assertIn("data", data)
    test_case.assertIn("meta", data)
    test_case.assertIn("timestamp", data["meta"])


def assert_error_envelope(test_case, data):
    """error_response 포맷을 검증한다

    기대 형식:
    {
        "success": false,
        "error": { "code": "...", "message": "..." },
        "meta": {...}
    }
    """
    test_case.assertIn("success", data)
    test_case.assertFalse(data["success"])
    test_case.assertIn("error", data)
    test_case.assertIn("code", data["error"])
    test_case.assertIn("message", data["error"])


def assert_paginated_envelope(test_case, data):
    """paginated_response 포맷을 검증한다

    기대 형식:
    {
        "success": true,
        "data": [...],
        "pagination": { "type": "offset"|"cursor", ... },
        "meta": {...}
    }
    """
    test_case.assertIn("success", data)
    test_case.assertTrue(data["success"])
    test_case.assertIn("data", data)
    test_case.assertIsInstance(data["data"], list)
    test_case.assertIn("pagination", data)
    test_case.assertIn("meta", data)


# ============================================================
# 기사 API 계약 검증
# ============================================================


class ArticleListContractTest(TestCase):
    """GET /api/v1/articles/ 응답이 프론트엔드 타입과 일치하는지 검증한다

    프론트엔드 타입: PaginatedResponse<ArticleSummary>
    """

    def setUp(self):
        self.client = APIClient()
        self.category = CategoryFactory(code="economy", name="경제")
        self.source = SourceFactory()
        self.article = ArticleFactory(
            category=self.category,
            source=self.source,
            title="테스트 기사",
            writer="홍길동",
        )
        kw = KeywordFactory(name="AI")
        ArticleKeywordFactory(article=self.article, keyword=kw)

    def test_기사_목록_응답_구조(self):
        """기사 목록 응답이 paginated_response 포맷을 따른다"""
        res = self.client.get("/api/v1/articles/")
        self.assertEqual(res.status_code, 200)
        assert_paginated_envelope(self, res.json())

    def test_기사_목록_아이템_필드(self):
        """기사 목록의 각 아이템이 JSON:API 구조를 갖는다"""
        res = self.client.get("/api/v1/articles/")
        items = res.json()["data"]
        self.assertGreater(len(items), 0)

        item = items[0]
        self.assertIn("id", item)
        self.assertIn("type", item)
        self.assertEqual(item["type"], "article")
        self.assertIn("attributes", item)
        self.assertIn("relationships", item)

    def test_기사_목록_attributes_필드(self):
        """attributes에 프론트엔드 ArticleSummary 필드가 존재한다"""
        res = self.client.get("/api/v1/articles/")
        attrs = res.json()["data"][0]["attributes"]

        required_fields = [
            "title", "summary", "writer", "write_date",
            "view_count", "like_count",
        ]
        for field in required_fields:
            self.assertIn(field, attrs, f"attributes에 '{field}' 필드가 없습니다")

    def test_기사_목록_relationships_필드(self):
        """relationships에 category, keywords가 존재한다"""
        res = self.client.get("/api/v1/articles/")
        rels = res.json()["data"][0]["relationships"]

        self.assertIn("category", rels)
        self.assertIn("keywords", rels)

        cat = rels["category"]
        self.assertIn("code", cat)
        self.assertIn("name", cat)

    def test_기사_목록_페이지네이션_필드(self):
        """pagination에 total_count, total_pages가 존재한다"""
        res = self.client.get("/api/v1/articles/")
        pagination = res.json()["pagination"]
        self.assertIn("total_count", pagination)
        self.assertIn("total_pages", pagination)

    def test_기사_목록_links_필드(self):
        """각 아이템에 _links(HATEOAS)가 존재한다"""
        res = self.client.get("/api/v1/articles/")
        item = res.json()["data"][0]
        self.assertIn("_links", item)
        self.assertIn("self", item["_links"])


class ArticleDetailContractTest(TestCase):
    """GET /api/v1/articles/<id> 응답이 ArticleDetail 타입과 일치하는지 검증한다"""

    def setUp(self):
        self.client = APIClient()
        self.category = CategoryFactory(code="IT_science", name="IT/과학")
        self.article = ArticleFactory(
            category=self.category,
            content="기사 본문 내용입니다.",
            url="https://example.com/news/1",
        )

    def test_기사_상세_응답_구조(self):
        """기사 상세 응답이 success_response 포맷을 따른다"""
        res = self.client.get(f"/api/v1/articles/{self.article.id}")
        self.assertEqual(res.status_code, 200)
        assert_success_envelope(self, res.json())

    def test_기사_상세_attributes에_content_포함(self):
        """상세 응답 attributes에 content, original_url이 포함된다"""
        res = self.client.get(f"/api/v1/articles/{self.article.id}")
        attrs = res.json()["data"]["attributes"]
        self.assertIn("content", attrs)
        self.assertIn("original_url", attrs)

    def test_존재하지_않는_기사_에러_응답(self):
        """존재하지 않는 기사 요청 시 error_response 포맷을 따른다"""
        res = self.client.get("/api/v1/articles/99999")
        self.assertEqual(res.status_code, 404)
        assert_error_envelope(self, res.json())


class ArticleLikeContractTest(TestCase):
    """POST/DELETE/GET /api/v1/articles/<id>/like 응답 검증"""

    def setUp(self):
        self.client = APIClient()
        self.user = UserFactory()
        self.article = ArticleFactory()
        self.client.force_authenticate(user=self.user)

    def test_좋아요_응답_필드(self):
        """좋아요 응답에 article_id, is_liked, like_count가 있다"""
        res = self.client.post(f"/api/v1/articles/{self.article.id}/like")
        self.assertEqual(res.status_code, 200)
        data = res.json()["data"]

        self.assertIn("article_id", data)
        self.assertIn("is_liked", data)
        self.assertIn("like_count", data)
        self.assertIsInstance(data["is_liked"], bool)
        self.assertIsInstance(data["like_count"], int)

    def test_좋아요_상태_조회_응답(self):
        """좋아요 상태 조회도 같은 구조를 반환한다"""
        res = self.client.get(f"/api/v1/articles/{self.article.id}/like")
        self.assertEqual(res.status_code, 200)
        data = res.json()["data"]
        self.assertIn("is_liked", data)


# ============================================================
# 인증 API 계약 검증
# ============================================================


class AuthContractTest(TestCase):
    """인증 API 응답이 프론트엔드 LoginResponse 타입과 일치하는지 검증한다

    백엔드 실제 구조:
    - 로그인: { user: {...}, tokens: { access_token, refresh_token } }
    """

    def setUp(self):
        self.client = APIClient()

    def test_회원가입_성공_응답_구조(self):
        """회원가입 성공 응답이 success_response 포맷을 따른다"""
        res = self.client.post("/api/v1/auth/register", {
            "email": "contract@test.com",
            "password": "StrongPass1!",
            "password_confirm": "StrongPass1!",
            "nickname": "계약테스트",
        }, format="json")
        self.assertEqual(res.status_code, 201)
        assert_success_envelope(self, res.json())

    def test_회원가입_1단계_응답에_이메일_포함(self):
        """회원가입 1단계 응답 data에 이메일이 포함된다"""
        res = self.client.post("/api/v1/auth/register", {
            "email": "contract2@test.com",
            "password": "StrongPass1!",
            "password_confirm": "StrongPass1!",
            "nickname": "계약테스트2",
        }, format="json")
        user_data = res.json()["data"]
        self.assertIn("email", user_data)
        self.assertEqual(user_data["email"], "contract2@test.com")

    def test_회원가입_2단계_응답에_사용자_정보_포함(self):
        """이메일 인증 완료 후 응답 data에 사용자 정보가 포함된다"""
        from accounts.models import PendingRegistration
        # 1단계
        self.client.post("/api/v1/auth/register", {
            "email": "contract3@test.com",
            "password": "StrongPass1!",
            "password_confirm": "StrongPass1!",
            "nickname": "계약테스트3",
        }, format="json")
        pending = PendingRegistration.objects.get(email="contract3@test.com")
        # 2단계
        res = self.client.post("/api/v1/auth/verify-email", {
            "email": "contract3@test.com",
            "code": pending.verification_code,
        }, format="json")
        self.assertEqual(res.status_code, 201)
        user_data = res.json()["data"]
        self.assertIn("id", user_data)
        self.assertIn("email", user_data)
        self.assertIn("nickname", user_data)

    def test_로그인_성공_응답에_토큰_포함(self):
        """로그인 응답에 tokens.access_token, tokens.refresh_token이 포함된다"""
        user = UserFactory()
        user.set_password("StrongPass1!")
        user.save()

        res = self.client.post("/api/v1/auth/login", {
            "email": user.email,
            "password": "StrongPass1!",
        }, format="json")
        self.assertEqual(res.status_code, 200)
        data = res.json()["data"]

        self.assertIn("user", data)
        self.assertIn("tokens", data)
        self.assertIn("access_token", data["tokens"])
        self.assertIn("refresh_token", data["tokens"])

    def test_로그인_사용자_정보_필드(self):
        """로그인 응답의 user에 id, email, nickname이 포함된다"""
        user = UserFactory()
        user.set_password("StrongPass1!")
        user.save()

        res = self.client.post("/api/v1/auth/login", {
            "email": user.email,
            "password": "StrongPass1!",
        }, format="json")
        user_data = res.json()["data"]["user"]

        self.assertIn("id", user_data)
        self.assertIn("email", user_data)
        self.assertIn("nickname", user_data)

    def test_로그인_실패_에러_응답(self):
        """잘못된 비밀번호 시 error_response 포맷을 따른다"""
        user = UserFactory()
        user.set_password("StrongPass1!")
        user.save()

        res = self.client.post("/api/v1/auth/login", {
            "email": user.email,
            "password": "WrongPassword1!",
        }, format="json")
        self.assertIn(res.status_code, [400, 401])
        assert_error_envelope(self, res.json())

    def test_미인증_요청_에러_응답(self):
        """인증 필요 엔드포인트에 미인증 시 에러 응답을 반환한다"""
        res = self.client.post("/api/v1/auth/logout", format="json")
        self.assertEqual(res.status_code, 401)


# ============================================================
# 채팅 API 계약 검증
# ============================================================


class ChatSessionContractTest(TestCase):
    """채팅 세션 API 응답이 프론트엔드 ChatSession 타입과 일치하는지 검증한다"""

    def setUp(self):
        self.client = APIClient()
        self.user = UserFactory()
        self.client.force_authenticate(user=self.user)

        self.session = ChatSessionFactory(user=self.user, title="테스트 세션")
        ChatMessageFactory(session=self.session, role="user", content="안녕하세요")
        ChatMessageFactory(
            session=self.session,
            role="assistant",
            content="안녕하세요! 무엇을 도와드릴까요?",
        )

    def test_세션_목록_응답_구조(self):
        """세션 목록 응답이 success_response 포맷을 따른다"""
        res = self.client.get("/api/v1/chat/sessions")
        self.assertEqual(res.status_code, 200)
        assert_success_envelope(self, res.json())

    def test_세션_목록_아이템_필드(self):
        """세션 목록 각 아이템에 id, title, message_count가 있다"""
        res = self.client.get("/api/v1/chat/sessions")
        sessions = res.json()["data"]
        self.assertGreater(len(sessions), 0)

        session = sessions[0]
        self.assertIn("id", session)
        self.assertIn("title", session)
        self.assertIn("message_count", session)
        self.assertIn("created_at", session)

    def test_세션_상세_응답에_메시지_포함(self):
        """세션 상세 응답에 messages 배열이 포함된다"""
        res = self.client.get(f"/api/v1/chat/sessions/{self.session.id}")
        self.assertEqual(res.status_code, 200)
        session_data = res.json()["data"]

        self.assertIn("messages", session_data)
        self.assertIsInstance(session_data["messages"], list)
        self.assertEqual(len(session_data["messages"]), 2)

    def test_채팅_메시지_필드(self):
        """채팅 메시지에 id, role, content, created_at이 있다"""
        res = self.client.get(f"/api/v1/chat/sessions/{self.session.id}")
        messages = res.json()["data"]["messages"]
        msg = messages[0]

        self.assertIn("id", msg)
        self.assertIn("role", msg)
        self.assertIn("content", msg)
        self.assertIn("created_at", msg)
        self.assertIn(msg["role"], ["user", "assistant"])


# ============================================================
# 마켓 API 계약 검증
# ============================================================


class MarketIndexContractTest(TestCase):
    """마켓 인덱스 API 응답이 프론트엔드 MarketIndex 타입과 일치하는지 검증한다"""

    def setUp(self):
        self.client = APIClient()
        MarketIndexFactory(
            name="KOSPI",
            value=2600.50,
            change=15.30,
            change_percent=0.59,
        )

    def test_마켓_인덱스_응답_구조(self):
        """마켓 인덱스 응답이 success_response 포맷을 따른다"""
        res = self.client.get("/api/v1/market/indices")
        self.assertEqual(res.status_code, 200)
        assert_success_envelope(self, res.json())

    def test_마켓_인덱스_필드(self):
        """마켓 인덱스에 name, value, change, change_percent가 있다"""
        res = self.client.get("/api/v1/market/indices")
        indices = res.json()["data"]
        self.assertGreater(len(indices), 0)

        idx = indices[0]
        self.assertIn("name", idx)
        self.assertIn("value", idx)
        self.assertIn("change", idx)
        self.assertIn("change_percent", idx)

    def test_마켓_인덱스_데이터_타입(self):
        """마켓 인덱스 필드의 데이터 타입이 올바르다"""
        res = self.client.get("/api/v1/market/indices")
        idx = res.json()["data"][0]

        self.assertIsInstance(idx["name"], str)
        self.assertIsInstance(idx["value"], (int, float))
        self.assertIsInstance(idx["change"], (int, float))
        self.assertIsInstance(idx["change_percent"], (int, float))


class TrendingStocksContractTest(TestCase):
    """트렌딩 종목 API 응답이 프론트엔드 RelatedStock 타입과 일치하는지 검증한다"""

    def setUp(self):
        self.client = APIClient()
        stock = StockFactory(symbol="005930", name="삼성전자")
        StockPriceFactory(stock=stock)
        article = ArticleFactory()
        ArticleStockFactory(article=article, stock=stock, sentiment="positive")

    def test_트렌딩_종목_응답_구조(self):
        """트렌딩 종목 응답이 success_response 포맷을 따른다"""
        res = self.client.get("/api/v1/market/trending")
        self.assertEqual(res.status_code, 200)
        assert_success_envelope(self, res.json())

    def test_트렌딩_종목_필드(self):
        """트렌딩 종목에 symbol, name, sentiment가 있다"""
        res = self.client.get("/api/v1/market/trending")
        stocks = res.json()["data"]
        self.assertGreater(len(stocks), 0)

        stock = stocks[0]
        self.assertIn("symbol", stock)
        self.assertIn("name", stock)
        self.assertIn("sentiment", stock)


# ============================================================
# 대시보드 API 계약 검증
# ============================================================


class DashboardContractTest(TestCase):
    """대시보드 API 응답이 프론트엔드 기대와 일치하는지 검증한다"""

    def setUp(self):
        self.client = APIClient()
        self.user = UserFactory()
        self.client.force_authenticate(user=self.user)

    def test_대시보드_응답_구조(self):
        """대시보드 응답이 success_response 포맷을 따른다"""
        res = self.client.get("/api/v1/dashboard/")
        self.assertEqual(res.status_code, 200)
        assert_success_envelope(self, res.json())

    def test_대시보드_핵심_필드_존재(self):
        """대시보드 응답에 핵심 통계 필드가 존재한다"""
        res = self.client.get("/api/v1/dashboard/")
        data = res.json()["data"]

        expected_fields = [
            "category_preferences",
            "keyword_preferences",
            "reading_history",
            "liked_articles",
            "chat_stats",
        ]
        for field in expected_fields:
            self.assertIn(field, data, f"대시보드에 '{field}' 필드가 없습니다")

    def test_대시보드_데이터_타입(self):
        """대시보드 필드 데이터 타입이 올바르다"""
        res = self.client.get("/api/v1/dashboard/")
        data = res.json()["data"]

        self.assertIsInstance(data["category_preferences"], dict)
        self.assertIsInstance(data["keyword_preferences"], dict)
        self.assertIsInstance(data["reading_history"], dict)
        self.assertIsInstance(data["liked_articles"], list)
        self.assertIsInstance(data["chat_stats"], dict)

    def test_미인증_대시보드_접근_거부(self):
        """미인증 사용자의 대시보드 접근이 거부된다"""
        anon_client = APIClient()
        res = anon_client.get("/api/v1/dashboard/")
        self.assertEqual(res.status_code, 401)


# ============================================================
# 공통 에러 응답 형식 검증
# ============================================================


class ErrorResponseContractTest(TestCase):
    """에러 응답이 프론트엔드 ApiError 타입과 일치하는지 검증한다"""

    def setUp(self):
        self.client = APIClient()

    def test_404_에러_응답_구조(self):
        """존재하지 않는 기사 접근 시 에러 구조를 반환한다"""
        res = self.client.get("/api/v1/articles/99999")
        assert_error_envelope(self, res.json())

    def test_유효성_검사_실패_에러(self):
        """유효성 검사 실패 시 에러 응답에 code, message가 포함된다"""
        res = self.client.post("/api/v1/auth/register", {
            "email": "invalid-email",
            "password": "weak",
            "password_confirm": "weak",
            "nickname": "a",
        }, format="json")
        self.assertIn(res.status_code, [400, 422])
        assert_error_envelope(self, res.json())

    def test_에러_응답_meta_필드(self):
        """에러 응답에도 meta 정보가 포함된다"""
        res = self.client.get("/api/v1/articles/99999")
        data = res.json()
        self.assertIn("meta", data)
        self.assertIn("timestamp", data["meta"])
