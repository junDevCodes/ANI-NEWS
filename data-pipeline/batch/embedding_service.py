"""Batch embedding service for pgvector using a GMS OpenAI-compatible endpoint."""

import argparse
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

_root = str(Path(__file__).resolve().parent.parent)
if _root not in sys.path:
    sys.path.insert(0, _root)

from common.logger import get_logger

logger = get_logger("embedding_service")

try:
    import openai
except ImportError:
    openai = None  # type: ignore

try:
    import psycopg2
except ImportError:
    psycopg2 = None  # type: ignore


class EmbeddingService:
    """Create embeddings and save them into pgvector column."""

    MODEL = "text-embedding-3-small"
    DIMENSIONS = 1536
    BASE_URL = "https://gms.ssafy.io/gmsapi/api.openai.com/v1"
    MAX_BATCH_INPUT = 100
    SAFE_API_BATCH_INPUT = 5
    MAX_TEXT_LENGTH = 8000
    RATE_LIMIT_DELAY = 0.1
    MAX_RETRIES = 3
    RETRY_DELAY = 2.0

    def __init__(
        self,
        api_key: str = "",
        model: str = "",
        dimensions: int = 0,
        db_config: Optional[Dict] = None,
        base_url: str = "",
    ):
        self._api_key = api_key
        self._model = model or self.MODEL
        self._dimensions = dimensions or self.DIMENSIONS
        self._base_url = base_url or self.BASE_URL
        self._db_config = db_config or {}
        self._client = None
        self._conn = None

    def _get_client(self):
        if self._client is None:
            if openai is None:
                raise RuntimeError("openai 패키지가 필요합니다. pip install openai")
            if not self._api_key:
                raise ValueError("GMS_KEY가 설정되지 않았습니다.")
            self._client = openai.OpenAI(api_key=self._api_key, base_url=self._base_url)
        return self._client

    def _get_connection(self):
        if self._conn is None or self._conn.closed:
            if psycopg2 is None:
                raise RuntimeError("psycopg2 패키지가 필요합니다. pip install psycopg2-binary")
            self._conn = psycopg2.connect(
                host=self._db_config.get("host", "localhost"),
                port=self._db_config.get("port", "5432"),
                database=self._db_config.get("name", "custom_news"),
                user=self._db_config.get("user", "ssafy"),
                password=self._db_config.get("password", "ssafy"),
            )
            self._conn.autocommit = True
        return self._conn

    def _prepare_text(self, title: str, content: str) -> str:
        text = f"{title}\n{title}\n\n{content}"
        if len(text) > self.MAX_TEXT_LENGTH:
            text = text[: self.MAX_TEXT_LENGTH]
        return text.strip()

    def generate_embedding(self, text: str) -> List[float]:
        client = self._get_client()

        for attempt in range(self.MAX_RETRIES):
            try:
                response = client.embeddings.create(
                    model=self._model,
                    input=text[: self.MAX_TEXT_LENGTH],
                    dimensions=self._dimensions,
                )
                return response.data[0].embedding
            except Exception as exc:
                if attempt < self.MAX_RETRIES - 1:
                    wait_time = self.RETRY_DELAY * (2**attempt)
                    logger.warning(
                        "임베딩 생성 재시도 (%d/%d), %.1f초 대기: %s",
                        attempt + 1,
                        self.MAX_RETRIES,
                        wait_time,
                        exc,
                    )
                    time.sleep(wait_time)
                else:
                    raise RuntimeError(f"임베딩 생성 실패 ({self.MAX_RETRIES}회 시도): {exc}")

    def batch_generate(self, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []

        client = self._get_client()
        truncated = [t[: self.MAX_TEXT_LENGTH] for t in texts]

        for attempt in range(self.MAX_RETRIES):
            try:
                response = client.embeddings.create(
                    model=self._model,
                    input=truncated,
                    dimensions=self._dimensions,
                )
                sorted_data = sorted(response.data, key=lambda d: d.index)
                return [d.embedding for d in sorted_data]
            except Exception as exc:
                if attempt < self.MAX_RETRIES - 1:
                    wait_time = self.RETRY_DELAY * (2**attempt)
                    logger.warning(
                        "배치 임베딩 재시도 (%d/%d), %.1f초 대기: %s",
                        attempt + 1,
                        self.MAX_RETRIES,
                        wait_time,
                        exc,
                    )
                    time.sleep(wait_time)
                else:
                    raise RuntimeError(f"배치 임베딩 실패 ({self.MAX_RETRIES}회 시도): {exc}")

    def fetch_articles_without_embedding(
        self,
        batch_size: int = 50,
        since: Optional[str] = None,
    ) -> List[Tuple[int, str, str]]:
        conn = self._get_connection()
        cursor = conn.cursor()

        query = """
            SELECT id, title, content
            FROM mynews_article
            WHERE embedding IS NULL
              AND deleted_at IS NULL
        """
        params = []

        if since:
            query += " AND write_date >= %s"
            params.append(since)

        query += " ORDER BY write_date DESC LIMIT %s"
        params.append(batch_size)

        cursor.execute(query, params)
        rows = cursor.fetchall()
        cursor.close()
        return rows

    def save_embedding(self, article_id: int, embedding: List[float]) -> bool:
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            vector_str = "[" + ",".join(str(v) for v in embedding) + "]"
            cursor.execute(
                """
                UPDATE mynews_article
                SET embedding = %s, updated_at = NOW()
                WHERE id = %s
                """,
                (vector_str, article_id),
            )
            cursor.close()
            return True
        except Exception as exc:
            logger.error("임베딩 저장 실패 (article_id=%d): %s", article_id, exc)
            return False

    def _save_chunk_result(
        self,
        chunk: Sequence[Tuple[int, str, str]],
        embeddings: Sequence[List[float]],
        stats: Dict,
    ):
        for (article_id, title, _), embedding in zip(chunk, embeddings):
            if self.save_embedding(article_id, embedding):
                stats["saved"] += 1
                stats["generated"] += 1
                logger.info("  임베딩 저장 id=%d, %s", article_id, title[:40])
            else:
                stats["failed"] += 1

    def _fallback_single(
        self,
        chunk: Sequence[Tuple[int, str, str]],
        start_index: int,
        stats: Dict,
    ):
        for article_id, title, content in chunk[start_index:]:
            text = self._prepare_text(title, content)
            try:
                embedding = self.generate_embedding(text)
                if self.save_embedding(article_id, embedding):
                    stats["saved"] += 1
                    stats["generated"] += 1
                    logger.info("  임베딩 저장 id=%d, %s", article_id, title[:40])
                else:
                    stats["failed"] += 1
            except Exception as exc:
                stats["failed"] += 1
                logger.error("  단건 임베딩 실패 (article_id=%d): %s", article_id, exc)

    def _process_chunk(self, chunk: Sequence[Tuple[int, str, str]], texts: Sequence[str], stats: Dict, offset: int):
        try:
            embeddings = self.batch_generate(list(texts))
        except Exception as exc:
            logger.error("배치 임베딩 생성 실패 (offset=%d): %s -> 단건 폴백", offset, exc)
            embeddings = []

        if len(embeddings) == len(chunk):
            self._save_chunk_result(chunk, embeddings, stats)
            return

        if embeddings:
            self._save_chunk_result(chunk, embeddings, stats)
            logger.warning(
                "배치 응답 누락 감지 (offset=%d): %d건 단건 폴백",
                offset,
                len(chunk) - len(embeddings),
            )

        self._fallback_single(chunk, len(embeddings), stats)

    def run(
        self,
        batch_size: int = 50,
        since: Optional[str] = None,
        dry_run: bool = False,
    ) -> Dict:
        stats = {
            "total_target": 0,
            "generated": 0,
            "saved": 0,
            "failed": 0,
            "skipped": 0,
        }

        logger.info(
            "임베딩 생성 배치 시작 (batch_size=%d, since=%s, dry_run=%s)",
            batch_size,
            since or "전체",
            dry_run,
        )

        if batch_size <= 0:
            logger.error("batch_size는 1 이상이어야 합니다: %s", batch_size)
            return stats

        articles = self.fetch_articles_without_embedding(batch_size, since)
        stats["total_target"] = len(articles)

        if not articles:
            logger.info("임베딩 생성 대상 기사가 없습니다")
            return stats

        logger.info("임베딩 생성 대상: %d건", len(articles))

        if dry_run:
            for article_id, title, _ in articles:
                logger.info("  [DRY-RUN] id=%d: %s", article_id, title[:50])
                stats["skipped"] += 1
            return stats

        chunk_size = max(1, min(self.MAX_BATCH_INPUT, self.SAFE_API_BATCH_INPUT, batch_size))
        for i in range(0, len(articles), chunk_size):
            chunk = articles[i : i + chunk_size]
            texts = [self._prepare_text(title, content) for _, title, content in chunk]
            self._process_chunk(chunk, texts, stats, i)

            if i + chunk_size < len(articles):
                time.sleep(self.RATE_LIMIT_DELAY)

        logger.info(
            "임베딩 생성 완료: 대상=%d, 생성=%d, 저장=%d, 실패=%d",
            stats["total_target"],
            stats["generated"],
            stats["saved"],
            stats["failed"],
        )
        return stats

    def close(self):
        if self._conn and not self._conn.closed:
            self._conn.close()
            self._conn = None
        self._client = None


def main():
    import config

    parser = argparse.ArgumentParser(description="GMS 임베딩 생성 배치")
    parser.add_argument("--batch-size", type=int, default=50, help="처리 대상 기사 수 (기본: 50)")
    parser.add_argument("--since", type=str, default=None, help="기사 시작 날짜 (YYYY-MM-DD)")
    parser.add_argument("--dry-run", action="store_true", help="저장 없이 대상만 출력")
    args = parser.parse_args()

    db_config = {
        "host": config.DB_HOST,
        "port": config.DB_PORT,
        "name": config.DB_NAME,
        "user": config.DB_USERNAME,
        "password": config.DB_PASSWORD,
    }

    service = EmbeddingService(
        api_key=config.GMS_KEY,
        model=config.GMS_EMBEDDING_MODEL,
        dimensions=config.GMS_EMBEDDING_DIMENSIONS,
        base_url=config.GMS_OPENAI_BASE_URL,
        db_config=db_config,
    )

    try:
        service.run(
            batch_size=args.batch_size,
            since=args.since,
            dry_run=args.dry_run,
        )
    finally:
        service.close()


if __name__ == "__main__":
    main()
