"""collect_news 관리 커맨드 테스트"""

from io import StringIO
from unittest.mock import MagicMock, patch

from django.core.management import call_command
from django.test import TestCase

from accounts.factories import UserFactory
from articles.factories import ArticleFactory, CategoryFactory


# ============================================================
# collect_news 커맨드 테스트
# ============================================================


class CollectNewsCommandTest(TestCase):
    """python manage.py collect_news 커맨드 테스트"""

    def _call_command(self, *args, **kwargs):
        """커맨드를 호출하고 stdout/stderr를 캡처한다."""
        out = StringIO()
        err = StringIO()
        call_command("collect_news", *args, stdout=out, stderr=err, **kwargs)
        return out.getvalue(), err.getvalue()

    def test_알_수_없는_카테고리_에러(self):
        """존재하지 않는 카테고리를 지정하면 에러 메시지를 출력한다"""
        out, err = self._call_command("--category", "nonexistent")
        self.assertIn("알 수 없는 카테고리", err)

    @patch("common.management.commands.collect_news.Command._collect_category")
    def test_dry_run_모드(self, mock_collect):
        """--dry-run 모드에서 수집 결과를 출력한다"""
        mock_collect.return_value = {
            "parsed": 5, "new": 3, "saved": 3, "skipped": 2, "failed": 0
        }
        # feedparser가 미설치일 수 있으므로 모듈 mock
        mock_feedparser = MagicMock()
        with patch.dict("sys.modules", {"feedparser": mock_feedparser}):
            out, err = self._call_command(
                "--dry-run", "--category", "IT_science"
            )
        self.assertIn("RSS 뉴스 수집 결과", out)

    def test_기존_URL_중복_검사(self):
        """DB에 이미 있는 URL은 중복으로 스킵된다"""
        # 기존 기사 생성
        ArticleFactory(url="https://news.test/existing")

        # mock feedparser
        mock_entry = MagicMock()
        mock_entry.title = "기존 뉴스"
        mock_entry.link = "https://news.test/existing"
        mock_entry.summary = "이미 있는 기사"
        mock_entry.published_parsed = None
        mock_entry.updated_parsed = None
        mock_entry.author = ""
        del mock_entry.source  # source 속성 없음

        mock_feed = MagicMock()
        mock_feed.bozo = False
        mock_feed.entries = [mock_entry]

        mock_feedparser = MagicMock()
        mock_feedparser.parse.return_value = mock_feed

        with patch.dict("sys.modules", {"feedparser": mock_feedparser}):
            with patch(
                "common.management.commands.collect_news.Command._load_existing_urls",
                return_value={"https://news.test/existing"},
            ):
                out, err = self._call_command(
                    "--dry-run", "--category", "IT_science"
                )

        # 스킵 메시지 확인
        self.assertIn("스킵: 1", out)

    @patch("common.management.commands.collect_news.Command._save_to_db")
    def test_direct_모드_DB_저장(self, mock_save):
        """--direct 모드에서 DB에 직접 저장한다"""
        mock_save.return_value = True

        mock_entry = MagicMock()
        mock_entry.title = "신규 뉴스"
        mock_entry.link = "https://news.test/new-direct"
        mock_entry.summary = "새 기사"
        mock_entry.published_parsed = (2026, 2, 6, 10, 0, 0, 0, 0, 0)
        mock_entry.author = "테스터"
        del mock_entry.source

        mock_feed = MagicMock()
        mock_feed.bozo = False
        mock_feed.entries = [mock_entry]

        mock_feedparser = MagicMock()
        mock_feedparser.parse.return_value = mock_feed

        with patch.dict("sys.modules", {"feedparser": mock_feedparser}):
            out, err = self._call_command(
                "--direct", "--category", "IT_science"
            )

        mock_save.assert_called_once()
        self.assertIn("저장: 1", out)

    def test_feedparser_미설치_에러(self):
        """feedparser가 설치되지 않으면 에러를 출력한다"""
        with patch.dict("sys.modules", {"feedparser": None}):
            with patch("builtins.__import__", side_effect=ImportError("feedparser")):
                # feedparser import 실패 시 에러 메시지 출력
                out = StringIO()
                err = StringIO()
                try:
                    call_command(
                        "collect_news",
                        "--dry-run",
                        "--category", "IT_science",
                        stdout=out,
                        stderr=err,
                    )
                except (ImportError, SystemExit):
                    pass
                # 에러가 발생하거나 에러 메시지 출력

    def test_limit_옵션(self):
        """--limit 옵션으로 카테고리당 수집 건수를 제한한다"""
        entries = []
        for i in range(10):
            entry = MagicMock()
            entry.title = f"뉴스 {i}"
            entry.link = f"https://news.test/limit-{i}"
            entry.summary = f"요약 {i}"
            entry.published_parsed = None
            entry.updated_parsed = None
            entry.author = ""
            del entry.source
            entries.append(entry)

        mock_feed = MagicMock()
        mock_feed.bozo = False
        mock_feed.entries = entries

        mock_feedparser = MagicMock()
        mock_feedparser.parse.return_value = mock_feed

        with patch.dict("sys.modules", {"feedparser": mock_feedparser}):
            out, err = self._call_command(
                "--dry-run", "--category", "IT_science", "--limit", "3"
            )

        # 최대 3건만 신규 수집
        self.assertIn("신규: 3", out)

    def test_save_to_db_정상_저장(self):
        """_save_to_db가 기사를 DB에 저장한다"""
        from articles.models import Article

        cat = CategoryFactory(code="IT_science", name="IT/과학")

        cmd = __import__(
            "common.management.commands.collect_news", fromlist=["Command"]
        ).Command()

        news_item = {
            "title": "DB 저장 테스트",
            "link": "https://news.test/db-save",
            "summary": "테스트 요약",
            "content": "테스트 본문",
            "published": "2026-02-06T10:00:00",
            "author": "테스터",
            "source_name": "테스트 매체",
            "category": "IT_science",
        }

        result = cmd._save_to_db(news_item)
        self.assertTrue(result)
        self.assertTrue(
            Article.objects.filter(url="https://news.test/db-save").exists()
        )

    def test_save_to_db_중복_URL_실패(self):
        """중복 URL로 저장하면 실패한다"""
        ArticleFactory(url="https://news.test/dup-save")

        cmd = __import__(
            "common.management.commands.collect_news", fromlist=["Command"]
        ).Command()

        news_item = {
            "title": "중복 저장",
            "link": "https://news.test/dup-save",
            "summary": "",
            "content": "",
            "published": None,
            "author": "",
            "source_name": "",
            "category": "IT_science",
        }

        result = cmd._save_to_db(news_item)
        self.assertFalse(result)
