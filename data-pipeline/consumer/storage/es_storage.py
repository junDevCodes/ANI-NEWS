"""Elasticsearch 인덱싱 백엔드

Kafka에서 소비한 뉴스 메시지를 Elasticsearch의 news 인덱스에 저장한다.
"""

import sys
from pathlib import Path
from typing import Dict, Optional

_root = str(Path(__file__).resolve().parent.parent.parent)
if _root not in sys.path:
    sys.path.insert(0, _root)

from common.logger import get_logger

logger = get_logger("es_storage")


class ElasticsearchStorage:
    """Elasticsearch 인덱싱 백엔드."""

    def __init__(self, es_url: str = "http://localhost:9200", index_name: str = "news"):
        self._es_url = es_url
        self._index_name = index_name
        self._client = None

    def _get_client(self):
        """ES 클라이언트를 지연 초기화한다."""
        if self._client is None:
            try:
                from elasticsearch import Elasticsearch
            except ImportError:
                raise RuntimeError("elasticsearch 패키지가 필요합니다: pip install elasticsearch")

            self._client = Elasticsearch(self._es_url, request_timeout=10)
            if not self._client.ping():
                self._client = None
                raise RuntimeError(f"Elasticsearch 연결 실패: {self._es_url}")

        return self._client

    def save(self, message: Dict, db_id: Optional[int] = None) -> bool:
        """뉴스 메시지를 Elasticsearch에 인덱싱한다.

        Args:
            message: Kafka 메시지 딕셔너리
            db_id: PostgreSQL에 저장된 기사 ID (있으면 _id로 사용)

        Returns:
            인덱싱 성공 여부
        """
        try:
            es = self._get_client()

            # ES 문서 구성
            raw_date = message.get("published", "")
            # ES 매핑이 "yyyy-MM-dd HH:mm:ss" 형식만 허용 → ISO의 'T'를 공백으로 변환
            if raw_date and "T" in str(raw_date):
                raw_date = str(raw_date).replace("T", " ")[:19]  # "2025-10-10 20:20:31"

            doc = {
                "id": db_id,
                "title": message.get("title", ""),
                "summary": message.get("summary", ""),
                "content": message.get("content", "") or message.get("summary", ""),
                "writer": message.get("author", ""),
                "write_date": raw_date,
                "category_name": message.get("category", ""),
                "source_name": message.get("source_name", ""),
                "keywords": message.get("keywords", []),
                "url": message.get("link", ""),
                "view_count": 0,
                "like_count": 0,
            }

            # db_id가 있으면 ES 문서 ID로 사용
            kwargs = {"index": self._index_name, "document": doc}
            if db_id:
                kwargs["id"] = str(db_id)

            es.index(**kwargs)
            logger.info("ES 인덱싱 성공: %s", message.get("title", "")[:40])
            return True

        except Exception as e:
            logger.error("ES 인덱싱 실패: %s — %s", message.get("title", "")[:30], e)
            return False

    def close(self):
        """클라이언트를 정리한다."""
        self._client = None
