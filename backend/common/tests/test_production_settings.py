"""프로덕션 보안 설정 회귀 테스트"""

from django.test import SimpleTestCase

from config.settings import production as prod_settings


class ProductionSecuritySettingsTest(SimpleTestCase):
    """프로덕션 보안 옵션이 강제되는지 검증한다."""

    def test_https_보안_옵션이_활성화되어야_한다(self):
        """프로덕션 설정에서 HTTPS 관련 보안 옵션이 활성화되어야 한다."""
        self.assertFalse(prod_settings.DEBUG)
        self.assertTrue(prod_settings.SECURE_SSL_REDIRECT)
        self.assertTrue(prod_settings.SESSION_COOKIE_SECURE)
        self.assertTrue(prod_settings.CSRF_COOKIE_SECURE)
        self.assertTrue(prod_settings.SECURE_CONTENT_TYPE_NOSNIFF)
        self.assertGreater(prod_settings.SECURE_HSTS_SECONDS, 0)
        self.assertTrue(prod_settings.SECURE_HSTS_INCLUDE_SUBDOMAINS)
        self.assertTrue(prod_settings.SECURE_HSTS_PRELOAD)
