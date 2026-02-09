"""generate_embeddings 관리 커맨드 테스트"""

from io import StringIO
from unittest.mock import MagicMock, patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from django.utils import timezone

from articles.factories import ArticleFactory


class GenerateEmbeddingsCommandTest(TestCase):
    """generate_embeddings 관리 커맨드 테스트"""

    def _call(self, *args, **kwargs):
        """커맨드를 호출하고 stdout 결과를 반환한다."""
        out = StringIO()
        err = StringIO()
        call_command("generate_embeddings", *args, stdout=out, stderr=err, **kwargs)
        return out.getvalue(), err.getvalue()

    # ============================================================
    # 입력 검증 테스트
    # ============================================================

    @patch("common.management.commands.generate_embeddings.openai", None)
    def test_openai_패키지_없으면_에러(self):
        """openai 패키지가 없으면 CommandError가 발생한다"""
        with self.assertRaises(CommandError) as ctx:
            self._call()
        self.assertIn("openai", str(ctx.exception))

    @patch("common.management.commands.generate_embeddings.openai", MagicMock())
    def test_API_키_없으면_에러(self):
        """OPENAI_API_KEY가 비어있으면 CommandError가 발생한다"""
        with self.settings(OPENAI_API_KEY=""):
            with self.assertRaises(CommandError) as ctx:
                self._call()
            self.assertIn("OPENAI_API_KEY", str(ctx.exception))

    @patch("common.management.commands.generate_embeddings.openai", MagicMock())
    def test_잘못된_날짜_형식(self):
        """since 옵션에 잘못된 날짜 형식을 주면 CommandError가 발생한다"""
        with self.settings(OPENAI_API_KEY="test-key"):
            with self.assertRaises(CommandError) as ctx:
                self._call("--since", "2026/02/01")
            self.assertIn("날짜 형식", str(ctx.exception))

    # ============================================================
    # 대상 기사 조회 테스트
    # ============================================================

    @patch("common.management.commands.generate_embeddings.openai", MagicMock())
    def test_대상_없으면_성공_메시지(self):
        """임베딩 대상 기사가 없으면 성공 메시지를 출력한다"""
        with self.settings(OPENAI_API_KEY="test-key"):
            out, _ = self._call()
            self.assertIn("대상 기사가 없습니다", out)

    @patch("common.management.commands.generate_embeddings.openai", MagicMock())
    def test_이미_임베딩_있는_기사_스킵(self):
        """이미 임베딩이 있는 기사는 대상에서 제외된다"""
        ArticleFactory(title="이미 있는 기사", embedding=[0.1] * 1536)
        with self.settings(OPENAI_API_KEY="test-key"):
            out, _ = self._call()
            self.assertIn("대상 기사가 없습니다", out)

    @patch("common.management.commands.generate_embeddings.openai", MagicMock())
    def test_force_옵션으로_기존_임베딩_재생성(self):
        """--force 옵션이면 기존 임베딩이 있어도 대상에 포함된다"""
        ArticleFactory(title="재생성 대상", embedding=[0.1] * 1536)
        with self.settings(OPENAI_API_KEY="test-key"):
            out, _ = self._call("--force", "--dry-run")
            self.assertIn("재생성 대상", out)

    # ============================================================
    # dry-run 테스트
    # ============================================================

    @patch("common.management.commands.generate_embeddings.openai", MagicMock())
    def test_dry_run_출력만(self):
        """--dry-run이면 대상 기사를 출력만 하고 저장하지 않는다"""
        article = ArticleFactory(title="드라이런 테스트 기사", embedding=None)
        with self.settings(OPENAI_API_KEY="test-key"):
            out, _ = self._call("--dry-run")
            self.assertIn("DRY-RUN", out)
            self.assertIn("드라이런 테스트 기사", out)
        # 저장 안됨 확인
        article.refresh_from_db()
        self.assertIsNone(article.embedding)

    # ============================================================
    # 정상 임베딩 생성 테스트
    # ============================================================

    @patch("common.management.commands.generate_embeddings.openai")
    def test_정상_임베딩_생성_및_저장(self, mock_openai):
        """임베딩을 생성하고 DB에 저장한다"""
        article = ArticleFactory(title="임베딩 테스트", embedding=None)

        # OpenAI API 모킹
        mock_emb = MagicMock()
        mock_emb.embedding = [0.42] * 1536
        mock_emb.index = 0

        mock_response = MagicMock()
        mock_response.data = [mock_emb]

        mock_client = MagicMock()
        mock_client.embeddings.create.return_value = mock_response
        mock_openai.OpenAI.return_value = mock_client

        with self.settings(OPENAI_API_KEY="test-key"):
            out, _ = self._call()

        self.assertIn("임베딩 저장", out)
        self.assertIn("생성 완료", out)

        # DB에 임베딩 저장 확인
        article.refresh_from_db()
        self.assertIsNotNone(article.embedding)

    @patch("common.management.commands.generate_embeddings.openai")
    def test_batch_size_제한(self, mock_openai):
        """--batch-size 옵션으로 처리 건수를 제한한다"""
        for i in range(5):
            ArticleFactory(title=f"기사{i}", embedding=None)

        mock_emb = MagicMock()
        mock_emb.embedding = [0.1] * 1536
        mock_emb.index = 0

        mock_response = MagicMock()
        mock_response.data = [mock_emb]

        mock_client = MagicMock()
        mock_client.embeddings.create.return_value = mock_response
        mock_openai.OpenAI.return_value = mock_client

        with self.settings(OPENAI_API_KEY="test-key"):
            out, _ = self._call("--batch-size", "2")

        self.assertIn("전체 대상:  2건", out)

    # ============================================================
    # 에러 처리 테스트
    # ============================================================

    @patch("common.management.commands.generate_embeddings.openai")
    def test_API_에러시_실패_카운트(self, mock_openai):
        """API 호출 실패 시 실패 카운트가 기록된다"""
        ArticleFactory(title="실패 기사", embedding=None)

        mock_client = MagicMock()
        mock_client.embeddings.create.side_effect = Exception("API 다운")
        mock_openai.OpenAI.return_value = mock_client

        with self.settings(OPENAI_API_KEY="test-key"):
            out, err = self._call()

        self.assertIn("실패", out)
