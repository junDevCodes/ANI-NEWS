"""OpenAI 임베딩 생성 서비스

PostgreSQL에 저장된 기사의 제목+본문을 OpenAI text-embedding-3-small 모델로
1536차원 벡터로 변환하여 pgvector에 저장한다.

사용법 (단독 실행):
    python -m batch.embedding_service                        # 임베딩 미생성 기사 전체
    python -m batch.embedding_service --batch-size 50        # 50건씩 배치
    python -m batch.embedding_service --since 2026-02-01     # 특정 날짜 이후 기사만
    python -m batch.embedding_service --dry-run              # 저장 없이 대상만 출력
"""

import argparse
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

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


# ============================================================
# 임베딩 서비스
# ============================================================


class EmbeddingService:
    """OpenAI API로 텍스트 임베딩을 생성하여 pgvector에 저장하는 서비스.

    기사의 제목과 본문을 결합하여 하나의 임베딩 벡터를 생성하고,
    PostgreSQL의 embedding 컬럼(pgvector VectorField)에 저장한다.
    """

    # 모델 설정
    MODEL = "text-embedding-3-small"
    DIMENSIONS = 1536
    # OpenAI 배치 API 최대 입력 수
    MAX_BATCH_INPUT = 100
    # 입력 텍스트 최대 길이 (문자 수 기준, 약 8000 토큰)
    MAX_TEXT_LENGTH = 8000
    # API 호출 간 대기 시간 (초) — Rate Limit 방지
    RATE_LIMIT_DELAY = 0.1
    # 재시도 설정
    MAX_RETRIES = 3
    RETRY_DELAY = 2.0

    def __init__(
        self,
        api_key: str = "",
        model: str = "",
        dimensions: int = 0,
        db_config: Optional[Dict] = None,
    ):
        self._api_key = api_key
        self._model = model or self.MODEL
        self._dimensions = dimensions or self.DIMENSIONS
        self._db_config = db_config or {}
        self._client = None
        self._conn = None

    def _get_client(self):
        """OpenAI 클라이언트를 지연 초기화한다."""
        if self._client is None:
            if openai is None:
                raise RuntimeError("openai 패키지가 필요합니다: pip install openai")
            if not self._api_key:
                raise ValueError("OPENAI_API_KEY가 설정되지 않았습니다")
            self._client = openai.OpenAI(api_key=self._api_key)
        return self._client

    def _get_connection(self):
        """PostgreSQL 연결을 지연 초기화한다."""
        if self._conn is None or self._conn.closed:
            if psycopg2 is None:
                raise RuntimeError("psycopg2 패키지가 필요합니다: pip install psycopg2-binary")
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
        """임베딩 입력용 텍스트를 준비한다.

        제목과 본문을 결합하되, 최대 길이를 제한한다.
        제목에 가중치를 주기 위해 2번 반복한다.
        """
        # 제목 2회 반복 + 구분자 + 본문
        text = f"{title}\n{title}\n\n{content}"
        if len(text) > self.MAX_TEXT_LENGTH:
            text = text[:self.MAX_TEXT_LENGTH]
        return text.strip()

    def generate_embedding(self, text: str) -> List[float]:
        """단일 텍스트에 대한 임베딩 벡터를 생성한다.

        Args:
            text: 임베딩할 텍스트

        Returns:
            1536차원 float 리스트

        Raises:
            RuntimeError: API 호출 실패 시
        """
        client = self._get_client()

        for attempt in range(self.MAX_RETRIES):
            try:
                response = client.embeddings.create(
                    model=self._model,
                    input=text[:self.MAX_TEXT_LENGTH],
                    dimensions=self._dimensions,
                )
                return response.data[0].embedding

            except Exception as e:
                if attempt < self.MAX_RETRIES - 1:
                    wait_time = self.RETRY_DELAY * (2 ** attempt)
                    logger.warning(
                        "임베딩 생성 재시도 (%d/%d), %s초 대기: %s",
                        attempt + 1, self.MAX_RETRIES, wait_time, e,
                    )
                    time.sleep(wait_time)
                else:
                    raise RuntimeError(f"임베딩 생성 실패 ({self.MAX_RETRIES}회 시도): {e}")

    def batch_generate(self, texts: List[str]) -> List[List[float]]:
        """여러 텍스트에 대한 임베딩을 배치로 생성한다.

        OpenAI embeddings.create는 리스트 입력을 지원하므로 한번의 API 호출로
        여러 임베딩을 생성한다.

        Args:
            texts: 임베딩할 텍스트 리스트 (최대 100개)

        Returns:
            임베딩 벡터 리스트
        """
        if not texts:
            return []

        client = self._get_client()
        truncated = [t[:self.MAX_TEXT_LENGTH] for t in texts]

        for attempt in range(self.MAX_RETRIES):
            try:
                response = client.embeddings.create(
                    model=self._model,
                    input=truncated,
                    dimensions=self._dimensions,
                )
                # 인덱스 순서대로 정렬하여 반환
                sorted_data = sorted(response.data, key=lambda d: d.index)
                return [d.embedding for d in sorted_data]

            except Exception as e:
                if attempt < self.MAX_RETRIES - 1:
                    wait_time = self.RETRY_DELAY * (2 ** attempt)
                    logger.warning(
                        "배치 임베딩 재시도 (%d/%d), %s초 대기: %s",
                        attempt + 1, self.MAX_RETRIES, wait_time, e,
                    )
                    time.sleep(wait_time)
                else:
                    raise RuntimeError(f"배치 임베딩 실패 ({self.MAX_RETRIES}회 시도): {e}")

    def fetch_articles_without_embedding(
        self,
        batch_size: int = 50,
        since: Optional[str] = None,
    ) -> List[Tuple[int, str, str]]:
        """임베딩이 없는 기사를 조회한다.

        Args:
            batch_size: 조회할 최대 건수
            since: 이 날짜 이후의 기사만 조회 (YYYY-MM-DD)

        Returns:
            (id, title, content) 튜플 리스트
        """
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
        """기사에 임베딩을 저장한다.

        Args:
            article_id: 기사 ID
            embedding: 1536차원 벡터

        Returns:
            저장 성공 여부
        """
        try:
            conn = self._get_connection()
            cursor = conn.cursor()

            # pgvector 형식: '[0.1, 0.2, ...]'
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

        except Exception as e:
            logger.error("임베딩 저장 실패 (article_id=%d): %s", article_id, e)
            return False

    def run(
        self,
        batch_size: int = 50,
        since: Optional[str] = None,
        dry_run: bool = False,
    ) -> Dict:
        """임베딩 생성 배치를 실행한다.

        Args:
            batch_size: 한번에 처리할 기사 수
            since: 이 날짜 이후의 기사만 처리
            dry_run: True면 저장 없이 대상만 출력

        Returns:
            처리 통계 딕셔너리
        """
        stats = {
            "total_target": 0,
            "generated": 0,
            "saved": 0,
            "failed": 0,
            "skipped": 0,
        }

        logger.info(
            "임베딩 생성 배치 시작 (batch_size=%d, since=%s, dry_run=%s)",
            batch_size, since or "전체", dry_run,
        )

        # 대상 기사 조회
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

        # 배치 단위로 임베딩 생성
        chunk_size = min(self.MAX_BATCH_INPUT, batch_size)
        for i in range(0, len(articles), chunk_size):
            chunk = articles[i:i + chunk_size]
            texts = [self._prepare_text(title, content) for _, title, content in chunk]

            try:
                embeddings = self.batch_generate(texts)

                for (article_id, title, _), embedding in zip(chunk, embeddings):
                    if self.save_embedding(article_id, embedding):
                        stats["saved"] += 1
                        stats["generated"] += 1
                        logger.info("  임베딩 저장: id=%d, %s", article_id, title[:40])
                    else:
                        stats["failed"] += 1

                # Rate Limit 방지
                if i + chunk_size < len(articles):
                    time.sleep(self.RATE_LIMIT_DELAY)

            except Exception as e:
                logger.error("배치 임베딩 생성 실패 (offset=%d): %s", i, e)
                stats["failed"] += len(chunk)

        logger.info(
            "임베딩 생성 완료: 대상=%d, 생성=%d, 저장=%d, 실패=%d",
            stats["total_target"], stats["generated"],
            stats["saved"], stats["failed"],
        )

        return stats

    def close(self):
        """리소스를 정리한다."""
        if self._conn and not self._conn.closed:
            self._conn.close()
            self._conn = None
        self._client = None


# ============================================================
# CLI 엔트리포인트
# ============================================================


def main():
    """커맨드라인 실행 엔트리포인트."""
    import config

    parser = argparse.ArgumentParser(description="OpenAI 임베딩 생성 배치")
    parser.add_argument("--batch-size", type=int, default=50, help="배치 크기 (기본: 50)")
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
        api_key=config.OPENAI_API_KEY,
        model=config.OPENAI_EMBEDDING_MODEL,
        dimensions=config.OPENAI_EMBEDDING_DIMENSIONS,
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
