"""
warm_cache 커맨드 테스트

캐시 워밍 커맨드의 동작을 검증합니다.
"""

from io import StringIO
from unittest.mock import patch

from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase

from articles.factories import ArticleFactory, CategoryFactory
from common.cache import categories_key, market_indices_key


class WarmCacheCommandTest(TestCase):
    """warm_cache 커맨드 테스트"""

    def setUp(self):
        cache.clear()

    def test_기본_실행_성공(self):
        """warm_cache가 에러 없이 실행되어야 한다"""
        out = StringIO()
        call_command("warm_cache", stdout=out)
        output = out.getvalue()
        self.assertIn("캐시 워밍 완료", output)

    def test_드라이런_모드(self):
        """--dry-run 시 실제 캐싱 없이 계획만 표시해야 한다"""
        out = StringIO()
        call_command("warm_cache", "--dry-run", stdout=out)
        output = out.getvalue()
        self.assertIn("DRY RUN", output)
        self.assertIn("캐시 워밍 완료", output)

    def test_카테고리_워밍(self):
        """카테고리 캐시 워밍이 동작해야 한다"""
        CategoryFactory(code="economy", name="경제")
        out = StringIO()
        call_command("warm_cache", "--only", "categories", stdout=out)
        output = out.getvalue()
        self.assertIn("categories", output)

    def test_기사_워밍(self):
        """기사 목록 캐시 워밍이 동작해야 한다"""
        cat = CategoryFactory(code="economy", name="경제")
        ArticleFactory.create_batch(3, category=cat)
        out = StringIO()
        call_command("warm_cache", "--only", "articles", stdout=out)
        output = out.getvalue()
        self.assertIn("articles", output)

    def test_마켓_워밍(self):
        """시장 데이터 캐시 워밍이 동작해야 한다"""
        out = StringIO()
        call_command("warm_cache", "--only", "market", stdout=out)
        output = out.getvalue()
        self.assertIn("market", output)

    def test_모델_미존재시_graceful_처리(self):
        """모델이 없어도 에러 없이 실행되어야 한다"""
        with patch("django.apps.apps.get_model", side_effect=LookupError("No model")):
            out = StringIO()
            call_command("warm_cache", stdout=out)
            output = out.getvalue()
            self.assertIn("캐시 워밍 완료", output)
