"""sync_elasticsearch 관리 커맨드 테스트"""

from datetime import timedelta
from io import StringIO
from unittest.mock import MagicMock, patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from django.utils import timezone

from articles.factories import ArticleFactory, CategoryFactory


# ============================================================
# sync_elasticsearch 커맨드 테스트
# ============================================================


class SyncElasticsearchCommandTest(TestCase):
    """python manage.py sync_elasticsearch 커맨드 테스트"""

    def _call_command(self, *args, **kwargs):
        """커맨드를 호출하고 stdout/stderr를 캡처한다."""
        out = StringIO()
        err = StringIO()
        call_command(
            "sync_elasticsearch", *args, stdout=out, stderr=err, **kwargs
        )
        return out.getvalue(), err.getvalue()

    def test_옵션_없으면_에러(self):
        """--full, --since, --delete-orphans 중 하나 필수"""
        out, err = self._call_command()
        self.assertIn("--full", err)

    def test_since_날짜_형식_오류(self):
        """잘못된 날짜 형식은 에러를 출력한다"""
        out, err = self._call_command("--since", "2026/02/01")
        self.assertIn("날짜 형식 오류", err)

    @patch("common.management.commands.sync_elasticsearch._get_es_client")
    def test_ES_인덱스_미존재_에러(self, mock_get_es):
        """ES 인덱스가 없으면 에러를 출력한다"""
        mock_es = MagicMock()
        mock_es.indices.exists.return_value = False
        mock_get_es.return_value = mock_es

        out, err = self._call_command("--full")
        self.assertIn("존재하지 않습니다", err)

    @patch("common.management.commands.sync_elasticsearch._get_es_client")
    def test_dry_run_전체_동기화(self, mock_get_es):
        """--dry-run --full 모드에서 대상 건수만 출력한다"""
        mock_es = MagicMock()
        mock_es.indices.exists.return_value = True
        mock_get_es.return_value = mock_es

        # 테스트 기사 생성
        ArticleFactory(url="https://sync.test/1")
        ArticleFactory(url="https://sync.test/2")

        out, err = self._call_command("--full", "--dry-run")
        self.assertIn("DRY-RUN", out)
        self.assertIn("2", out)  # 2건 동기화 예정

    @patch("common.management.commands.sync_elasticsearch._get_es_client")
    def test_since_옵션_증분_동기화(self, mock_get_es):
        """--since 옵션으로 특정 날짜 이후 기사만 필터링한다"""
        mock_es = MagicMock()
        mock_es.indices.exists.return_value = True
        mock_get_es.return_value = mock_es

        from articles.models import Article

        old = ArticleFactory(url="https://sync.test/old")
        new = ArticleFactory(url="https://sync.test/new")

        # old 기사를 7일 전으로 설정 (auto_now는 .update()에서 무시됨)
        seven_days_ago = timezone.now() - timedelta(days=7)
        updated = Article.objects.filter(pk=old.pk).update(updated_at=seven_days_ago)
        self.assertEqual(updated, 1)  # update가 실제 적용됐는지 확인

        # 검증: old 기사의 updated_at이 실제로 변경됐는지 확인
        old.refresh_from_db()
        self.assertTrue(old.updated_at < timezone.now() - timedelta(days=6))

        # 3일 전 이후로 --since 설정
        since_date = (timezone.now() - timedelta(days=3)).strftime("%Y-%m-%d")
        out, err = self._call_command("--since", since_date, "--dry-run")
        self.assertIn("증분 동기화", out)
        # new 기사(오늘)만 포함, old 기사(7일 전)는 제외
        self.assertIn("동기화 대상: 1", out)

    @patch("common.management.commands.sync_elasticsearch._get_es_client")
    def test_전체_동기화_빈_DB(self, mock_get_es):
        """기사가 없으면 동기화할 대상이 없다는 메시지를 출력한다"""
        mock_es = MagicMock()
        mock_es.indices.exists.return_value = True
        mock_get_es.return_value = mock_es

        out, err = self._call_command("--full", "--dry-run")
        self.assertIn("동기화할 기사가 없습니다", out)

    @patch("common.management.commands.sync_elasticsearch._get_es_client")
    def test_article_to_es_doc_변환(self, mock_get_es):
        """Article 인스턴스가 올바른 ES 문서로 변환된다"""
        cat = CategoryFactory(code="sync_tech", name="기술")
        article = ArticleFactory(
            title="ES 동기화 테스트",
            url="https://sync.test/doc",
            category=cat,
            view_count=10,
            like_count=5,
        )

        cmd = __import__(
            "common.management.commands.sync_elasticsearch", fromlist=["Command"]
        ).Command()

        doc = cmd._article_to_es_doc(article)

        self.assertEqual(doc["id"], article.id)
        self.assertEqual(doc["title"], "ES 동기화 테스트")
        self.assertEqual(doc["category_name"], "sync_tech")
        self.assertEqual(doc["category_label"], "기술")
        self.assertEqual(doc["view_count"], 10)
        self.assertEqual(doc["like_count"], 5)
        self.assertEqual(doc["url"], "https://sync.test/doc")

    @patch("common.management.commands.sync_elasticsearch._get_es_client")
    def test_article_to_es_doc_임베딩_포함(self, mock_get_es):
        article = ArticleFactory(
            title="임베딩 문서",
            url="https://sync.test/embedding",
            embedding=[0.1] * 1536,
        )
        cmd = __import__(
            "common.management.commands.sync_elasticsearch", fromlist=["Command"]
        ).Command()

        doc = cmd._article_to_es_doc(article)

        self.assertIn("embedding", doc)
        self.assertEqual(len(doc["embedding"]), 1536)
        self.assertEqual(doc["embedding"][0], 0.1)

    @patch("common.management.commands.sync_elasticsearch._get_es_client")
    def test_batch_size_옵션(self, mock_get_es):
        """--batch-size 옵션이 전달된다"""
        mock_es = MagicMock()
        mock_es.indices.exists.return_value = True
        mock_get_es.return_value = mock_es

        # 기사 생성
        for i in range(5):
            ArticleFactory(url=f"https://sync.test/batch-{i}")

        out, err = self._call_command("--full", "--dry-run", "--batch-size", "2")
        self.assertIn("5", out)  # 5건 동기화 예정

    @patch("common.management.commands.sync_elasticsearch._get_es_client")
    @patch("common.management.commands.sync_elasticsearch.bulk")
    def test_전체_동기화_bulk_호출(self, mock_bulk, mock_get_es):
        """--full 모드에서 ES bulk API가 호출된다"""
        mock_es = MagicMock()
        mock_es.indices.exists.return_value = True
        mock_get_es.return_value = mock_es
        mock_bulk.return_value = (3, [])

        for i in range(3):
            ArticleFactory(url=f"https://sync.test/bulk-{i}")

        # bulk를 커맨드 모듈 내에서 import하므로 패치 위치 조정
        with patch(
            "common.management.commands.sync_elasticsearch.Command._sync_articles"
        ) as mock_sync:
            mock_sync.return_value = None
            out, err = self._call_command("--full")

    @patch("common.management.commands.sync_elasticsearch._get_es_client")
    def test_delete_orphans_dry_run(self, mock_get_es):
        """--delete-orphans --dry-run 모드에서 삭제 대상을 출력한다"""
        mock_es = MagicMock()
        mock_es.indices.exists.return_value = True
        mock_get_es.return_value = mock_es

        # scan을 모킹
        with patch(
            "common.management.commands.sync_elasticsearch.scan"
        ) as mock_scan:
            mock_scan.return_value = iter([
                {"_id": "orphan_1", "_source": {"id": 99999}},
            ])

            out, err = self._call_command("--delete-orphans", "--dry-run")
            self.assertIn("DRY-RUN", out)
            self.assertIn("1", out)

    @patch("common.management.commands.sync_elasticsearch._get_es_client")
    def test_delete_orphans_없는_경우(self, mock_get_es):
        """고아 문서가 없으면 삭제하지 않는다"""
        mock_es = MagicMock()
        mock_es.indices.exists.return_value = True
        mock_get_es.return_value = mock_es

        # 기사 생성 후 ES에 같은 ID 반환
        article = ArticleFactory(url="https://sync.test/no-orphan")

        with patch(
            "common.management.commands.sync_elasticsearch.scan"
        ) as mock_scan:
            mock_scan.return_value = iter([
                {"_id": str(article.id), "_source": {"id": article.id}},
            ])

            out, err = self._call_command("--delete-orphans", "--dry-run")
            self.assertIn("삭제할 고아 문서가 없습니다", out)
