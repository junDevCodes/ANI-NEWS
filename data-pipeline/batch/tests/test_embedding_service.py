"""임베딩 서비스 단위 테스트"""

import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch, PropertyMock

_root = str(Path(__file__).resolve().parent.parent.parent)
if _root not in sys.path:
    sys.path.insert(0, _root)

from batch.embedding_service import EmbeddingService


# ============================================================
# _prepare_text 테스트
# ============================================================


class PrepareTextTest(unittest.TestCase):
    """텍스트 전처리 테스트"""

    def setUp(self):
        self.service = EmbeddingService(api_key="test-key")

    def test_제목_2회_반복_포함(self):
        """제목이 2번 반복되어 포함되어야 한다"""
        text = self.service._prepare_text("테스트 제목", "테스트 본문")
        self.assertEqual(text.count("테스트 제목"), 2)

    def test_본문_포함(self):
        """본문이 포함되어야 한다"""
        text = self.service._prepare_text("제목", "본문 내용입니다")
        self.assertIn("본문 내용입니다", text)

    def test_최대_길이_제한(self):
        """MAX_TEXT_LENGTH를 초과하면 잘라낸다"""
        long_content = "가" * 10000
        text = self.service._prepare_text("제목", long_content)
        self.assertLessEqual(len(text), EmbeddingService.MAX_TEXT_LENGTH)

    def test_빈_문자열(self):
        """빈 입력도 처리한다"""
        text = self.service._prepare_text("", "")
        self.assertEqual(text, "")


# ============================================================
# generate_embedding 테스트
# ============================================================


class GenerateEmbeddingTest(unittest.TestCase):
    """단일 임베딩 생성 테스트"""

    def setUp(self):
        self.service = EmbeddingService(api_key="test-key")
        self.service.RETRY_DELAY = 0  # 테스트 속도를 위해 대기 제거

    @patch("batch.embedding_service.openai")
    def test_정상_임베딩_생성(self, mock_openai):
        """OpenAI API 호출이 성공하면 임베딩 벡터를 반환한다"""
        mock_embedding = MagicMock()
        mock_embedding.embedding = [0.1] * 1536

        mock_response = MagicMock()
        mock_response.data = [mock_embedding]

        mock_client = MagicMock()
        mock_client.embeddings.create.return_value = mock_response
        mock_openai.OpenAI.return_value = mock_client

        result = self.service.generate_embedding("테스트 텍스트")

        self.assertEqual(len(result), 1536)
        self.assertEqual(result[0], 0.1)

    @patch("batch.embedding_service.openai")
    def test_API_키_없으면_에러(self, mock_openai):
        """API 키가 없으면 ValueError가 발생한다"""
        service = EmbeddingService(api_key="")
        with self.assertRaises(ValueError):
            service.generate_embedding("테스트")

    @patch("batch.embedding_service.openai")
    def test_재시도_후_성공(self, mock_openai):
        """첫 번째 시도 실패 후 재시도에서 성공한다"""
        mock_embedding = MagicMock()
        mock_embedding.embedding = [0.5] * 1536

        mock_response = MagicMock()
        mock_response.data = [mock_embedding]

        mock_client = MagicMock()
        mock_client.embeddings.create.side_effect = [
            Exception("일시적 오류"),
            mock_response,
        ]
        mock_openai.OpenAI.return_value = mock_client

        result = self.service.generate_embedding("테스트")
        self.assertEqual(len(result), 1536)
        self.assertEqual(mock_client.embeddings.create.call_count, 2)

    @patch("batch.embedding_service.openai")
    def test_최대_재시도_초과시_에러(self, mock_openai):
        """MAX_RETRIES 초과 시 RuntimeError가 발생한다"""
        mock_client = MagicMock()
        mock_client.embeddings.create.side_effect = Exception("API 오류")
        mock_openai.OpenAI.return_value = mock_client

        with self.assertRaises(RuntimeError):
            self.service.generate_embedding("테스트")

        self.assertEqual(
            mock_client.embeddings.create.call_count,
            EmbeddingService.MAX_RETRIES,
        )


# ============================================================
# batch_generate 테스트
# ============================================================


class BatchGenerateTest(unittest.TestCase):
    """배치 임베딩 생성 테스트"""

    def setUp(self):
        self.service = EmbeddingService(api_key="test-key")
        self.service.RETRY_DELAY = 0

    @patch("batch.embedding_service.openai")
    def test_빈_리스트(self, mock_openai):
        """빈 리스트 입력 시 빈 리스트를 반환한다"""
        result = self.service.batch_generate([])
        self.assertEqual(result, [])

    @patch("batch.embedding_service.openai")
    def test_여러_텍스트_배치_생성(self, mock_openai):
        """여러 텍스트를 한번의 API 호출로 생성한다"""
        emb1 = MagicMock()
        emb1.embedding = [0.1] * 1536
        emb1.index = 0

        emb2 = MagicMock()
        emb2.embedding = [0.2] * 1536
        emb2.index = 1

        mock_response = MagicMock()
        mock_response.data = [emb2, emb1]  # 순서가 바뀌어 옴

        mock_client = MagicMock()
        mock_client.embeddings.create.return_value = mock_response
        mock_openai.OpenAI.return_value = mock_client

        result = self.service.batch_generate(["텍스트1", "텍스트2"])

        self.assertEqual(len(result), 2)
        # 인덱스 순서대로 정렬 확인
        self.assertEqual(result[0][0], 0.1)
        self.assertEqual(result[1][0], 0.2)


# ============================================================
# run 통합 테스트
# ============================================================


class RunTest(unittest.TestCase):
    """배치 실행 통합 테스트"""

    def setUp(self):
        self.service = EmbeddingService(
            api_key="test-key",
            db_config={"host": "localhost"},
        )
        self.service.RATE_LIMIT_DELAY = 0
        self.service.RETRY_DELAY = 0

    def test_대상_없으면_빈_통계(self):
        """임베딩 대상 기사가 없으면 빈 통계를 반환한다"""
        self.service.fetch_articles_without_embedding = MagicMock(return_value=[])

        stats = self.service.run(batch_size=10)

        self.assertEqual(stats["total_target"], 0)
        self.assertEqual(stats["generated"], 0)

    def test_dry_run_저장_안함(self):
        """dry_run=True이면 저장하지 않는다"""
        self.service.fetch_articles_without_embedding = MagicMock(
            return_value=[(1, "테스트 기사", "테스트 본문")]
        )
        self.service.save_embedding = MagicMock()

        stats = self.service.run(dry_run=True)

        self.assertEqual(stats["total_target"], 1)
        self.assertEqual(stats["skipped"], 1)
        self.service.save_embedding.assert_not_called()

    @patch("batch.embedding_service.openai")
    def test_정상_배치_실행(self, mock_openai):
        """정상적으로 배치 처리가 완료된다"""
        # 대상 기사 모킹
        self.service.fetch_articles_without_embedding = MagicMock(
            return_value=[
                (1, "기사1", "본문1"),
                (2, "기사2", "본문2"),
            ]
        )

        # OpenAI API 모킹
        emb1 = MagicMock()
        emb1.embedding = [0.1] * 1536
        emb1.index = 0
        emb2 = MagicMock()
        emb2.embedding = [0.2] * 1536
        emb2.index = 1

        mock_response = MagicMock()
        mock_response.data = [emb1, emb2]

        mock_client = MagicMock()
        mock_client.embeddings.create.return_value = mock_response
        mock_openai.OpenAI.return_value = mock_client

        # 저장 모킹
        self.service.save_embedding = MagicMock(return_value=True)

        stats = self.service.run(batch_size=10)

        self.assertEqual(stats["total_target"], 2)
        self.assertEqual(stats["generated"], 2)
        self.assertEqual(stats["saved"], 2)
        self.assertEqual(stats["failed"], 0)

    @patch("batch.embedding_service.openai")
    def test_저장_실패시_failed_증가(self, mock_openai):
        """임베딩 저장 실패 시 failed 카운트가 증가한다"""
        self.service.fetch_articles_without_embedding = MagicMock(
            return_value=[(1, "기사1", "본문1")]
        )

        emb1 = MagicMock()
        emb1.embedding = [0.1] * 1536
        emb1.index = 0

        mock_response = MagicMock()
        mock_response.data = [emb1]

        mock_client = MagicMock()
        mock_client.embeddings.create.return_value = mock_response
        mock_openai.OpenAI.return_value = mock_client

        self.service.save_embedding = MagicMock(return_value=False)

        stats = self.service.run(batch_size=10)

        self.assertEqual(stats["failed"], 1)
        self.assertEqual(stats["saved"], 0)

    @patch("batch.embedding_service.openai")
    def test_API_에러시_failed_카운트(self, mock_openai):
        """API 호출 실패 시 해당 청크 전체가 failed로 기록된다"""
        self.service.fetch_articles_without_embedding = MagicMock(
            return_value=[
                (1, "기사1", "본문1"),
                (2, "기사2", "본문2"),
            ]
        )

        mock_client = MagicMock()
        mock_client.embeddings.create.side_effect = Exception("API 다운")
        mock_openai.OpenAI.return_value = mock_client

        stats = self.service.run(batch_size=10)

        self.assertEqual(stats["failed"], 2)
        self.assertEqual(stats["generated"], 0)


# ============================================================
# save_embedding 테스트
# ============================================================


class SaveEmbeddingTest(unittest.TestCase):
    """임베딩 저장 테스트"""

    @patch("batch.embedding_service.psycopg2")
    def test_정상_저장(self, mock_psycopg2):
        """임베딩을 정상적으로 저장한다"""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_conn.cursor.return_value = mock_cursor
        mock_psycopg2.connect.return_value = mock_conn

        service = EmbeddingService(
            api_key="test-key",
            db_config={"host": "localhost"},
        )

        result = service.save_embedding(42, [0.1, 0.2, 0.3])

        self.assertTrue(result)
        mock_cursor.execute.assert_called_once()
        # pgvector 형식 확인
        call_args = mock_cursor.execute.call_args[0]
        self.assertIn("[0.1,0.2,0.3]", call_args[1][0])

    @patch("batch.embedding_service.psycopg2")
    def test_DB_에러시_False(self, mock_psycopg2):
        """DB 에러 시 False를 반환한다"""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.execute.side_effect = Exception("DB 오류")
        mock_conn.cursor.return_value = mock_cursor
        mock_psycopg2.connect.return_value = mock_conn

        service = EmbeddingService(
            api_key="test-key",
            db_config={"host": "localhost"},
        )

        result = service.save_embedding(42, [0.1, 0.2, 0.3])

        self.assertFalse(result)


if __name__ == "__main__":
    unittest.main()
