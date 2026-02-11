"""Unit tests for embedding_service."""

import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

_root = str(Path(__file__).resolve().parent.parent.parent)
if _root not in sys.path:
    sys.path.insert(0, _root)

from batch.embedding_service import EmbeddingService


def _mock_embedding_response(count: int, value: float = 0.1):
    response = MagicMock()
    data = []
    for idx in range(count):
        emb = MagicMock()
        emb.embedding = [value] * 1536
        emb.index = idx
        data.append(emb)
    response.data = data
    return response


class PrepareTextTest(unittest.TestCase):
    def setUp(self):
        self.service = EmbeddingService(api_key="test-key")

    def test_title_is_repeated_twice(self):
        text = self.service._prepare_text("테스트 제목", "본문")
        self.assertEqual(text.count("테스트 제목"), 2)

    def test_content_is_included(self):
        text = self.service._prepare_text("제목", "본문 내용입니다")
        self.assertIn("본문 내용입니다", text)

    def test_text_is_trimmed_to_max_length(self):
        long_content = "가" * 10000
        text = self.service._prepare_text("제목", long_content)
        self.assertLessEqual(len(text), EmbeddingService.MAX_TEXT_LENGTH)

    def test_empty_input_returns_empty(self):
        self.assertEqual(self.service._prepare_text("", ""), "")


class GenerateEmbeddingTest(unittest.TestCase):
    def setUp(self):
        self.service = EmbeddingService(api_key="test-key", base_url="https://gms.test/v1")
        self.service.RETRY_DELAY = 0

    @patch("batch.embedding_service.openai")
    def test_generate_embedding_success(self, mock_openai):
        mock_client = MagicMock()
        mock_client.embeddings.create.return_value = _mock_embedding_response(1)
        mock_openai.OpenAI.return_value = mock_client

        result = self.service.generate_embedding("테스트 텍스트")

        self.assertEqual(len(result), 1536)
        mock_openai.OpenAI.assert_called_once_with(
            api_key="test-key",
            base_url="https://gms.test/v1",
        )

    @patch("batch.embedding_service.openai")
    def test_missing_api_key_raises_error(self, mock_openai):
        service = EmbeddingService(api_key="")
        with self.assertRaises(ValueError) as ctx:
            service.generate_embedding("테스트")
        self.assertIn("GMS_KEY", str(ctx.exception))

    @patch("batch.embedding_service.openai")
    def test_retry_then_success(self, mock_openai):
        mock_client = MagicMock()
        mock_client.embeddings.create.side_effect = [Exception("temporary"), _mock_embedding_response(1)]
        mock_openai.OpenAI.return_value = mock_client

        result = self.service.generate_embedding("테스트")
        self.assertEqual(len(result), 1536)
        self.assertEqual(mock_client.embeddings.create.call_count, 2)

    @patch("batch.embedding_service.openai")
    def test_max_retry_exceeded_raises_runtime_error(self, mock_openai):
        mock_client = MagicMock()
        mock_client.embeddings.create.side_effect = Exception("API error")
        mock_openai.OpenAI.return_value = mock_client

        with self.assertRaises(RuntimeError):
            self.service.generate_embedding("테스트")
        self.assertEqual(mock_client.embeddings.create.call_count, EmbeddingService.MAX_RETRIES)


class BatchGenerateTest(unittest.TestCase):
    def setUp(self):
        self.service = EmbeddingService(api_key="test-key")
        self.service.RETRY_DELAY = 0

    @patch("batch.embedding_service.openai")
    def test_empty_list_returns_empty(self, mock_openai):
        self.assertEqual(self.service.batch_generate([]), [])

    @patch("batch.embedding_service.openai")
    def test_batch_generate_sorts_by_index(self, mock_openai):
        emb1 = MagicMock()
        emb1.embedding = [0.1] * 1536
        emb1.index = 0
        emb2 = MagicMock()
        emb2.embedding = [0.2] * 1536
        emb2.index = 1

        mock_response = MagicMock()
        mock_response.data = [emb2, emb1]
        mock_client = MagicMock()
        mock_client.embeddings.create.return_value = mock_response
        mock_openai.OpenAI.return_value = mock_client

        result = self.service.batch_generate(["텍스트1", "텍스트2"])
        self.assertEqual(len(result), 2)
        self.assertEqual(result[0][0], 0.1)
        self.assertEqual(result[1][0], 0.2)


class RunTest(unittest.TestCase):
    def setUp(self):
        self.service = EmbeddingService(api_key="test-key", db_config={"host": "localhost"})
        self.service.RATE_LIMIT_DELAY = 0
        self.service.RETRY_DELAY = 0

    def test_no_target_returns_empty_stats(self):
        self.service.fetch_articles_without_embedding = MagicMock(return_value=[])
        stats = self.service.run(batch_size=10)
        self.assertEqual(stats["total_target"], 0)
        self.assertEqual(stats["generated"], 0)

    def test_dry_run_does_not_save(self):
        self.service.fetch_articles_without_embedding = MagicMock(
            return_value=[(1, "테스트 기사", "본문")]
        )
        self.service.save_embedding = MagicMock()
        stats = self.service.run(dry_run=True)
        self.assertEqual(stats["total_target"], 1)
        self.assertEqual(stats["skipped"], 1)
        self.service.save_embedding.assert_not_called()

    @patch("batch.embedding_service.openai")
    def test_run_success(self, mock_openai):
        self.service.fetch_articles_without_embedding = MagicMock(
            return_value=[(1, "기사1", "본문1"), (2, "기사2", "본문2")]
        )

        mock_client = MagicMock()
        mock_client.embeddings.create.return_value = _mock_embedding_response(2)
        mock_openai.OpenAI.return_value = mock_client

        self.service.save_embedding = MagicMock(return_value=True)
        stats = self.service.run(batch_size=10)
        self.assertEqual(stats["total_target"], 2)
        self.assertEqual(stats["generated"], 2)
        self.assertEqual(stats["saved"], 2)
        self.assertEqual(stats["failed"], 0)

    @patch("batch.embedding_service.openai")
    def test_run_api_failure_counts_failed(self, mock_openai):
        self.service.fetch_articles_without_embedding = MagicMock(
            return_value=[(1, "기사1", "본문1"), (2, "기사2", "본문2")]
        )
        mock_client = MagicMock()
        mock_client.embeddings.create.side_effect = Exception("API down")
        mock_openai.OpenAI.return_value = mock_client

        stats = self.service.run(batch_size=10)
        self.assertEqual(stats["failed"], 2)
        self.assertEqual(stats["generated"], 0)

    @patch("batch.embedding_service.openai")
    def test_run_batch_failure_fallback_to_single_success(self, mock_openai):
        self.service.fetch_articles_without_embedding = MagicMock(
            return_value=[(1, "기사1", "본문1"), (2, "기사2", "본문2")]
        )
        self.service.save_embedding = MagicMock(return_value=True)

        def side_effect(*, model, input, dimensions):
            texts = input if isinstance(input, list) else [input]
            if len(texts) > 1:
                raise Exception("batch failed")
            return _mock_embedding_response(1, value=0.3)

        mock_client = MagicMock()
        mock_client.embeddings.create.side_effect = side_effect
        mock_openai.OpenAI.return_value = mock_client

        stats = self.service.run(batch_size=10)
        self.assertEqual(stats["generated"], 2)
        self.assertEqual(stats["saved"], 2)
        self.assertEqual(stats["failed"], 0)
        self.assertGreaterEqual(mock_client.embeddings.create.call_count, 3)

    @patch("batch.embedding_service.openai")
    def test_run_uses_safe_api_chunk_size(self, mock_openai):
        rows = [(i, f"기사{i}", f"본문{i}") for i in range(1, 12)]
        self.service.fetch_articles_without_embedding = MagicMock(return_value=rows)
        self.service.save_embedding = MagicMock(return_value=True)

        def side_effect(*, model, input, dimensions):
            texts = input if isinstance(input, list) else [input]
            return _mock_embedding_response(len(texts), value=0.4)

        mock_client = MagicMock()
        mock_client.embeddings.create.side_effect = side_effect
        mock_openai.OpenAI.return_value = mock_client

        stats = self.service.run(batch_size=11)
        self.assertEqual(stats["generated"], 11)
        calls = mock_client.embeddings.create.call_args_list
        self.assertEqual(len(calls), 3)
        for call in calls:
            self.assertLessEqual(len(call.kwargs["input"]), 5)

    @patch("batch.embedding_service.openai")
    def test_run_until_empty_repeats_rounds(self, mock_openai):
        self.service.fetch_articles_without_embedding = MagicMock(
            side_effect=[
                [(1, "기사1", "본문1"), (2, "기사2", "본문2")],
                [(3, "기사3", "본문3")],
                [],
            ]
        )
        self.service.save_embedding = MagicMock(return_value=True)

        def side_effect(*, model, input, dimensions):
            texts = input if isinstance(input, list) else [input]
            return _mock_embedding_response(len(texts), value=0.5)

        mock_client = MagicMock()
        mock_client.embeddings.create.side_effect = side_effect
        mock_openai.OpenAI.return_value = mock_client

        stats = self.service.run(batch_size=2, until_empty=True)
        self.assertEqual(stats["rounds"], 2)
        self.assertEqual(stats["total_target"], 3)
        self.assertEqual(stats["generated"], 3)
        self.assertEqual(self.service.fetch_articles_without_embedding.call_count, 3)


class SaveEmbeddingTest(unittest.TestCase):
    @patch("batch.embedding_service.psycopg2")
    def test_save_embedding_success(self, mock_psycopg2):
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_conn.cursor.return_value = mock_cursor
        mock_psycopg2.connect.return_value = mock_conn

        service = EmbeddingService(api_key="test-key", db_config={"host": "localhost"})
        result = service.save_embedding(42, [0.1, 0.2, 0.3])

        self.assertTrue(result)
        mock_cursor.execute.assert_called_once()
        sql_args = mock_cursor.execute.call_args[0]
        self.assertIn("[0.1,0.2,0.3]", sql_args[1][0])

    @patch("batch.embedding_service.psycopg2")
    def test_save_embedding_returns_false_on_db_error(self, mock_psycopg2):
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.execute.side_effect = Exception("DB error")
        mock_conn.cursor.return_value = mock_cursor
        mock_psycopg2.connect.return_value = mock_conn

        service = EmbeddingService(api_key="test-key", db_config={"host": "localhost"})
        result = service.save_embedding(42, [0.1, 0.2, 0.3])
        self.assertFalse(result)


if __name__ == "__main__":
    unittest.main()
