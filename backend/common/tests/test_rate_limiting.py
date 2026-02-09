"""Rate Limiting 통합 테스트

모든 스코프별 Rate Limit 설정이 올바르게 구성되어 있는지 확인하고,
ScopedRateThrottle의 동작을 직접 테스트한다.
"""

from unittest.mock import MagicMock, patch

from django.test import TestCase, RequestFactory
from rest_framework.throttling import (
    AnonRateThrottle,
    ScopedRateThrottle,
    UserRateThrottle,
)

from accounts.factories import UserFactory


# ============================================================
# 설정 검증 테스트
# ============================================================


class ThrottleConfigTest(TestCase):
    """Rate Limit 설정이 올바르게 구성되어 있는지 확인한다"""

    def test_기본_스로틀_클래스_설정(self):
        """DEFAULT_THROTTLE_CLASSES에 3개 클래스가 설정되어 있다"""
        from config.settings.base import REST_FRAMEWORK
        classes = REST_FRAMEWORK["DEFAULT_THROTTLE_CLASSES"]
        self.assertIn("rest_framework.throttling.AnonRateThrottle", classes)
        self.assertIn("rest_framework.throttling.UserRateThrottle", classes)
        self.assertIn("rest_framework.throttling.ScopedRateThrottle", classes)

    def test_익명_사용자_제한(self):
        """anon 스로틀 레이트가 설정되어 있다"""
        from config.settings.base import REST_FRAMEWORK
        rates = REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]
        self.assertIn("anon", rates)
        self.assertEqual(rates["anon"], "100/minute")

    def test_인증_사용자_제한(self):
        """user 스로틀 레이트가 설정되어 있다"""
        from config.settings.base import REST_FRAMEWORK
        rates = REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]
        self.assertIn("user", rates)
        self.assertEqual(rates["user"], "300/minute")

    def test_회원가입_제한(self):
        """auth_register 스코프 레이트가 설정되어 있다"""
        from config.settings.base import REST_FRAMEWORK
        rates = REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]
        self.assertEqual(rates["auth_register"], "5/minute")

    def test_로그인_제한(self):
        """auth_login 스코프 레이트가 설정되어 있다"""
        from config.settings.base import REST_FRAMEWORK
        rates = REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]
        self.assertEqual(rates["auth_login"], "10/minute")

    def test_토큰_갱신_제한(self):
        """auth_refresh 스코프 레이트가 설정되어 있다"""
        from config.settings.base import REST_FRAMEWORK
        rates = REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]
        self.assertEqual(rates["auth_refresh"], "30/minute")

    def test_채팅_메시지_제한(self):
        """chat_message 스코프 레이트가 설정되어 있다"""
        from config.settings.base import REST_FRAMEWORK
        rates = REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]
        self.assertEqual(rates["chat_message"], "10/minute")

    def test_기사_작성_제한(self):
        """article_write 스코프 레이트가 설정되어 있다"""
        from config.settings.base import REST_FRAMEWORK
        rates = REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]
        self.assertEqual(rates["article_write"], "10/minute")

    def test_좋아요_제한(self):
        """article_like 스코프 레이트가 설정되어 있다"""
        from config.settings.base import REST_FRAMEWORK
        rates = REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]
        self.assertEqual(rates["article_like"], "60/minute")


# ============================================================
# 뷰 throttle_scope 설정 검증 테스트
# ============================================================


class ViewThrottleScopeTest(TestCase):
    """각 뷰에 올바른 throttle_scope가 설정되어 있는지 확인한다"""

    def test_회원가입_뷰_스코프(self):
        """RegisterView에 auth_register 스코프가 설정되어 있다"""
        from accounts.views import RegisterView
        self.assertEqual(RegisterView.throttle_scope, "auth_register")

    def test_로그인_뷰_스코프(self):
        """LoginView에 auth_login 스코프가 설정되어 있다"""
        from accounts.views import LoginView
        self.assertEqual(LoginView.throttle_scope, "auth_login")

    def test_토큰_갱신_뷰_스코프(self):
        """TokenRefreshView에 auth_refresh 스코프가 설정되어 있다"""
        from accounts.views import TokenRefreshView
        self.assertEqual(TokenRefreshView.throttle_scope, "auth_refresh")

    def test_채팅_메시지_뷰_스코프(self):
        """ChatMessageView에 chat_message 스코프가 설정되어 있다"""
        from chat.views import ChatMessageView
        self.assertEqual(ChatMessageView.throttle_scope, "chat_message")

    def test_기사_작성_뷰_스코프(self):
        """ArticleCreateView에 article_write 스코프가 설정되어 있다"""
        from articles.views import ArticleCreateView
        self.assertEqual(ArticleCreateView.throttle_scope, "article_write")

    def test_기사_좋아요_뷰_스코프(self):
        """ArticleLikeView에 article_like 스코프가 설정되어 있다"""
        from articles.views import ArticleLikeView
        self.assertEqual(ArticleLikeView.throttle_scope, "article_like")


# ============================================================
# ScopedRateThrottle 동작 테스트
# ============================================================


class ScopedRateThrottleBehaviorTest(TestCase):
    """ScopedRateThrottle의 핵심 동작을 테스트한다"""

    def setUp(self):
        self.factory = RequestFactory()

    def test_스코프_없는_뷰는_통과(self):
        """throttle_scope가 없는 뷰는 항상 허용한다"""
        throttle = ScopedRateThrottle()
        view = MagicMock()
        del view.throttle_scope  # throttle_scope 속성 제거

        request = self.factory.get("/")
        result = throttle.allow_request(request, view)
        self.assertTrue(result)

    def test_레이트_파싱(self):
        """ScopedRateThrottle이 레이트 문자열을 올바르게 파싱한다"""
        throttle = ScopedRateThrottle()
        num, duration = throttle.parse_rate("10/minute")
        self.assertEqual(num, 10)
        self.assertEqual(duration, 60)

    def test_레이트_파싱_시간(self):
        """시간 단위 레이트가 올바르게 파싱된다"""
        throttle = ScopedRateThrottle()
        num, duration = throttle.parse_rate("100/hour")
        self.assertEqual(num, 100)
        self.assertEqual(duration, 3600)

    def test_레이트_파싱_일(self):
        """일 단위 레이트가 올바르게 파싱된다"""
        throttle = ScopedRateThrottle()
        num, duration = throttle.parse_rate("1000/day")
        self.assertEqual(num, 1000)
        self.assertEqual(duration, 86400)


# ============================================================
# 테스트 환경 검증
# ============================================================


class TestEnvironmentThrottleTest(TestCase):
    """테스트 환경에서 throttle이 올바르게 비활성화되어 있는지 확인한다"""

    def test_테스트_환경_스로틀_비활성화(self):
        """testing.py에서 DEFAULT_THROTTLE_CLASSES가 비어있다"""
        from django.conf import settings
        classes = settings.REST_FRAMEWORK.get("DEFAULT_THROTTLE_CLASSES", [])
        self.assertEqual(classes, [])

    def test_테스트_환경_레이트_비어있음(self):
        """testing.py에서 DEFAULT_THROTTLE_RATES가 비어있다"""
        from django.conf import settings
        rates = settings.REST_FRAMEWORK.get("DEFAULT_THROTTLE_RATES", {})
        self.assertEqual(rates, {})
