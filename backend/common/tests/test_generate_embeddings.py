"""Tests for generate_embeddings management command."""

from io import StringIO
from unittest.mock import MagicMock, patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from articles.factories import ArticleFactory
from articles.models import Article
from common.management.commands.generate_embeddings import Command as EmbeddingCommand


def _mock_embedding_response(count: int, value: float = 0.1):
    response = MagicMock()
    data = []
    for idx in range(count):
        emb = MagicMock()
        emb.index = idx
        emb.embedding = [value] * 1536
        data.append(emb)
    response.data = data
    return response


class GenerateEmbeddingsCommandTest(TestCase):
    def _call(self, *args, **kwargs):
        out = StringIO()
        err = StringIO()
        call_command("generate_embeddings", *args, stdout=out, stderr=err, **kwargs)
        return out.getvalue(), err.getvalue()

    @patch("common.management.commands.generate_embeddings.openai", None)
    def test_openai_package_missing_raises_error(self):
        with self.assertRaises(CommandError) as ctx:
            self._call()
        self.assertIn("openai", str(ctx.exception))

    @patch("common.management.commands.generate_embeddings.openai", MagicMock())
    def test_missing_gms_key_raises_error(self):
        with self.settings(GMS_KEY=""):
            with self.assertRaises(CommandError) as ctx:
                self._call()
        self.assertIn("GMS_KEY", str(ctx.exception))

    @patch("common.management.commands.generate_embeddings.openai", MagicMock())
    def test_until_empty_and_force_is_invalid(self):
        with self.settings(GMS_KEY="test-key"):
            with self.assertRaises(CommandError) as ctx:
                self._call("--until-empty", "--force")
        self.assertIn("함께 사용할 수 없습니다", str(ctx.exception))

    @patch("common.management.commands.generate_embeddings.openai", MagicMock())
    def test_invalid_since_format_raises_error(self):
        with self.settings(GMS_KEY="test-key"):
            with self.assertRaises(CommandError) as ctx:
                self._call("--since", "2026/02/01")
        self.assertIn("YYYY-MM-DD", str(ctx.exception))

    @patch("common.management.commands.generate_embeddings.openai", MagicMock())
    def test_no_target_articles_prints_success_message(self):
        with self.settings(GMS_KEY="test-key"):
            out, _ = self._call()
        self.assertIn("임베딩 생성 대상 기사가 없습니다", out)

    @patch("common.management.commands.generate_embeddings.openai", MagicMock())
    def test_dry_run_does_not_save_embedding(self):
        article = ArticleFactory(title="테스트 기사", embedding=None)
        with self.settings(GMS_KEY="test-key"):
            out, _ = self._call("--dry-run")
        self.assertIn("DRY-RUN", out)
        article.refresh_from_db()
        self.assertIsNone(article.embedding)

    @patch("common.management.commands.generate_embeddings.openai")
    def test_normal_generation_saves_embeddings_with_base_url(self, mock_openai):
        article = ArticleFactory(title="임베딩 테스트", embedding=None)

        mock_client = MagicMock()
        mock_client.embeddings.create.return_value = _mock_embedding_response(1, value=0.42)
        mock_openai.OpenAI.return_value = mock_client

        with self.settings(
            GMS_KEY="test-key",
            GMS_OPENAI_BASE_URL="https://example.gms/v1",
            GMS_EMBEDDING_MODEL="text-embedding-3-small",
            GMS_EMBEDDING_DIMENSIONS=1536,
        ):
            out, _ = self._call()

        mock_openai.OpenAI.assert_called_once_with(
            api_key="test-key",
            base_url="https://example.gms/v1",
        )
        self.assertIn("임베딩 저장", out)
        article.refresh_from_db()
        self.assertIsNotNone(article.embedding)

    @patch("common.management.commands.generate_embeddings.openai")
    def test_safe_api_chunk_size_is_applied(self, mock_openai):
        for idx in range(12):
            ArticleFactory(title=f"기사{idx}", embedding=None)

        def side_effect(*, model, input, dimensions):
            texts = input if isinstance(input, list) else [input]
            return _mock_embedding_response(len(texts), value=0.2)

        mock_client = MagicMock()
        mock_client.embeddings.create.side_effect = side_effect
        mock_openai.OpenAI.return_value = mock_client

        with self.settings(GMS_KEY="test-key"):
            self._call("--batch-size", "12")

        calls = mock_client.embeddings.create.call_args_list
        self.assertEqual(len(calls), 3)
        for call in calls:
            payload = call.kwargs["input"]
            self.assertLessEqual(len(payload), 5)

    @patch("common.management.commands.generate_embeddings.openai")
    def test_batch_failure_falls_back_to_single_generation(self, mock_openai):
        ArticleFactory(title="기사1", embedding=None)
        ArticleFactory(title="기사2", embedding=None)

        def side_effect(*, model, input, dimensions):
            texts = input if isinstance(input, list) else [input]
            if len(texts) > 1:
                raise Exception("batch failed")
            return _mock_embedding_response(1, value=0.3)

        mock_client = MagicMock()
        mock_client.embeddings.create.side_effect = side_effect
        mock_openai.OpenAI.return_value = mock_client

        with self.settings(GMS_KEY="test-key"):
            self._call("--batch-size", "2")

        self.assertEqual(Article.objects.filter(embedding__isnull=False).count(), 2)
        self.assertEqual(
            mock_client.embeddings.create.call_count,
            EmbeddingCommand.MAX_RETRIES + 2,
        )

    @patch("common.management.commands.generate_embeddings.openai")
    def test_api_error_increments_failed_count(self, mock_openai):
        ArticleFactory(title="실패 기사", embedding=None)
        mock_client = MagicMock()
        mock_client.embeddings.create.side_effect = Exception("API down")
        mock_openai.OpenAI.return_value = mock_client

        with self.settings(GMS_KEY="test-key"):
            out, _ = self._call("--batch-size", "1")

        self.assertIn("실패", out)
        self.assertEqual(Article.objects.filter(embedding__isnull=False).count(), 0)

    @patch("common.management.commands.generate_embeddings.openai")
    def test_until_empty_stops_when_no_targets_left(self, mock_openai):
        for idx in range(3):
            ArticleFactory(title=f"기사{idx}", embedding=None)

        def side_effect(*, model, input, dimensions):
            texts = input if isinstance(input, list) else [input]
            return _mock_embedding_response(len(texts), value=0.6)

        mock_client = MagicMock()
        mock_client.embeddings.create.side_effect = side_effect
        mock_openai.OpenAI.return_value = mock_client

        with self.settings(GMS_KEY="test-key"):
            out, _ = self._call("--batch-size", "2", "--until-empty")

        self.assertIn("라운드", out)
        self.assertEqual(Article.objects.filter(embedding__isnull=False).count(), 3)
