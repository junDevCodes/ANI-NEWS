"""Phase 7 회귀 테스트 — TASK-050 크리티컬 버그 수정 검증.

BDD 시나리오 기반:
1. 카테고리 기본값이 빈 문자열로 전체 기사를 반환한다
2. OAuth Google ID Token의 exp/iss 미충족 시 거부한다
3. _get_user_preference_dict가 dict/list/None을 안전하게 변환한다
"""

import base64
import json
import time
from unittest.mock import MagicMock, patch

from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from accounts.factories import UserFactory
from articles.factories import ArticleFactory, CategoryFactory


# ============================================================
# 1. 카테고리 기본값 — "전체" 매직 스트링 제거 검증
# ============================================================


class CategoryDefaultRegressionTest(TestCase):
    """카테고리 파라미터 없이 기사 목록 조회 시 전체 기사가 반환되는지 검증한다."""

    @classmethod
    def setUpTestData(cls):
        cls.cat_economy = CategoryFactory(code="economy", name="경제")
        cls.cat_it = CategoryFactory(code="it", name="IT")
        cls.economy_articles = ArticleFactory.create_batch(
            3, category=cls.cat_economy
        )
        cls.it_articles = ArticleFactory.create_batch(2, category=cls.cat_it)

    def setUp(self):
        self.client = APIClient()
        self.url = reverse("articles:article-list")

    def test_카테고리_파라미터_없으면_전체_기사_반환(self):
        """BDD: category 파라미터 없이 요청 → 전체 기사 반환."""
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # 경제(3) + IT(2) = 5건 모두 반환
        self.assertEqual(response.data["pagination"]["total_count"], 5)

    def test_특정_카테고리_필터링_정상_동작(self):
        """BDD: category=economy 전달 → 경제 기사만 반환."""
        response = self.client.get(self.url, {"category": "economy"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["pagination"]["total_count"], 3)

    def test_빈_문자열_카테고리는_전체_조회(self):
        """BDD: category='' (빈 문자열) → 전체 기사 반환."""
        response = self.client.get(self.url, {"category": ""})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["pagination"]["total_count"], 5)

    def test_인코딩_이슈_없음(self):
        """BDD: 카테고리 기본값에 '?꾩껜' 같은 인코딩 깨짐이 없다."""
        from articles.models import Article

        # 모델 메서드 직접 호출: 기본값이 빈 문자열이어야 함
        articles, count = Article.get_article_list()
        self.assertEqual(count, 5)


# ============================================================
# 2. OAuth Google ID Token exp/iss 검증
# ============================================================


def _make_id_token(payload: dict) -> str:
    """테스트용 JWT ID Token을 생성한다 (서명 생략)."""
    header = base64.urlsafe_b64encode(
        json.dumps({"alg": "RS256", "typ": "JWT"}).encode()
    ).rstrip(b"=").decode()
    body = base64.urlsafe_b64encode(
        json.dumps(payload).encode()
    ).rstrip(b"=").decode()
    signature = base64.urlsafe_b64encode(b"fake-signature").rstrip(b"=").decode()
    return f"{header}.{body}.{signature}"


@override_settings(
    GOOGLE_CLIENT_ID="test-client-id",
    GOOGLE_CLIENT_SECRET="test-secret",
)
class OAuthExpIssRegressionTest(TestCase):
    """Google OAuth ID Token의 exp/iss 검증이 정확히 동작하는지 확인한다."""

    def setUp(self):
        self.valid_payload = {
            "aud": "test-client-id",
            "email": "test@gmail.com",
            "email_verified": True,
            "name": "Test User",
            "iss": "https://accounts.google.com",
            "exp": int(time.time()) + 3600,
        }

    def _call_exchange(self, payload):
        """_exchange_google_code를 호출하여 결과를 반환한다."""
        from accounts.views import _exchange_google_code

        token = _make_id_token(payload)
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"id_token": token}

        with patch("accounts.views.requests.post", return_value=mock_response):
            return _exchange_google_code("fake-auth-code")

    def test_유효한_토큰은_사용자정보_반환(self):
        """BDD: 정상 토큰 → email/name 반환."""
        result = self._call_exchange(self.valid_payload)
        self.assertIsNotNone(result)
        self.assertEqual(result["email"], "test@gmail.com")
        self.assertEqual(result["name"], "Test User")

    def test_만료된_토큰은_거부(self):
        """BDD: exp가 과거 → None 반환 (401 원인)."""
        expired = {**self.valid_payload, "exp": int(time.time()) - 3600}
        result = self._call_exchange(expired)
        self.assertIsNone(result)

    def test_잘못된_issuer는_거부(self):
        """BDD: iss가 Google이 아닌 경우 → None 반환."""
        bad_iss = {**self.valid_payload, "iss": "https://evil.com"}
        result = self._call_exchange(bad_iss)
        self.assertIsNone(result)

    def test_iss_accounts_google_com도_허용(self):
        """BDD: iss='accounts.google.com' (https 없음) → 허용."""
        alt_iss = {**self.valid_payload, "iss": "accounts.google.com"}
        result = self._call_exchange(alt_iss)
        self.assertIsNotNone(result)

    def test_exp_누락시_만료로_간주(self):
        """BDD: exp 클레임이 없으면 만료된 것으로 간주."""
        no_exp = {k: v for k, v in self.valid_payload.items() if k != "exp"}
        result = self._call_exchange(no_exp)
        self.assertIsNone(result)

    def test_iss_누락시_거부(self):
        """BDD: iss 클레임이 없으면 거부."""
        no_iss = {k: v for k, v in self.valid_payload.items() if k != "iss"}
        result = self._call_exchange(no_iss)
        self.assertIsNone(result)


# ============================================================
# 3. _get_user_preference_dict 타입 안전성 검증
# ============================================================


class UserPreferenceDictRegressionTest(TestCase):
    """_get_user_preference_dict가 다양한 타입을 안전하게 처리하는지 검증한다."""

    @classmethod
    def setUpTestData(cls):
        cls.user = UserFactory()

    def test_dict_반환시_키_리스트로_변환(self):
        """BDD: get_my_favorite_category가 dict를 반환하면 키 리스트로 변환."""
        from chat.views import _get_user_preference_dict

        mock_dict = {"경제": 5, "IT": 3}
        with patch(
            "articles.models.Article.get_my_favorite_category",
            return_value=mock_dict,
        ), patch(
            "articles.models.Article.get_my_favorite_key_word",
            return_value={"삼성": 2},
        ):
            result = _get_user_preference_dict(self.user.id)

        self.assertIsInstance(result["categories"], list)
        self.assertIn("경제", result["categories"])
        self.assertIn("IT", result["categories"])
        self.assertEqual(result["keywords"], ["삼성"])

    def test_빈_dict_반환시_빈_리스트(self):
        """BDD: 좋아요 이력 없으면 빈 리스트 반환."""
        from chat.views import _get_user_preference_dict

        with patch(
            "articles.models.Article.get_my_favorite_category",
            return_value={},
        ), patch(
            "articles.models.Article.get_my_favorite_key_word",
            return_value={},
        ):
            result = _get_user_preference_dict(self.user.id)

        self.assertEqual(result["categories"], [])
        self.assertEqual(result["keywords"], [])

    def test_예외_발생시_안전한_기본값_반환(self):
        """BDD: 내부 오류 시에도 빈 리스트를 포함한 dict 반환."""
        from chat.views import _get_user_preference_dict

        with patch(
            "articles.models.Article.get_my_favorite_category",
            side_effect=Exception("DB 오류"),
        ):
            result = _get_user_preference_dict(self.user.id)

        self.assertEqual(result, {"categories": [], "keywords": []})

    def test_coerce_to_list_tuple_처리(self):
        """BDD: tuple이 반환되어도 list로 변환."""
        from chat.views import _coerce_to_list

        self.assertEqual(_coerce_to_list(("a", "b")), ["a", "b"])

    def test_coerce_to_list_None_처리(self):
        """BDD: None이 반환되면 빈 리스트."""
        from chat.views import _coerce_to_list

        self.assertEqual(_coerce_to_list(None), [])

    def test_coerce_to_list_숫자_처리(self):
        """BDD: 예상치 못한 타입(int)도 빈 리스트 반환."""
        from chat.views import _coerce_to_list

        self.assertEqual(_coerce_to_list(42), [])
