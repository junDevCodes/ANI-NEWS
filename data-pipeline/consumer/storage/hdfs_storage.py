"""HDFS 아카이빙 백엔드

Kafka에서 소비한 뉴스 메시지를 HDFS에 JSON 파일로 아카이빙한다.
"""

import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict

_root = str(Path(__file__).resolve().parent.parent.parent)
if _root not in sys.path:
    sys.path.insert(0, _root)

from common.logger import get_logger

logger = get_logger("hdfs_storage")


class HDFSStorage:
    """HDFS JSON 아카이빙 백엔드."""

    def __init__(
        self,
        hdfs_url: str = "http://localhost:9870",
        hdfs_user: str = "hdfs",
        base_path: str = "/user/news/realtime/",
    ):
        self._hdfs_url = hdfs_url
        self._hdfs_user = hdfs_user
        self._base_path = base_path.rstrip("/") + "/"
        self._client = None

    def _get_client(self):
        """HDFS 클라이언트를 지연 초기화한다."""
        if self._client is None:
            try:
                from hdfs import InsecureClient
            except ImportError:
                raise RuntimeError("hdfs 패키지가 필요합니다: pip install hdfs")

            self._client = InsecureClient(self._hdfs_url, user=self._hdfs_user)

        return self._client

    def save(self, message: Dict) -> bool:
        """뉴스 메시지를 HDFS에 JSON 파일로 저장한다.

        Args:
            message: Kafka 메시지 딕셔너리

        Returns:
            저장 성공 여부
        """
        try:
            client = self._get_client()

            # 파일명 생성: YYYYMMDD_제목(50자).json
            write_date = datetime.now()
            if message.get("published"):
                try:
                    write_date = datetime.fromisoformat(message["published"])
                except (ValueError, TypeError):
                    pass

            title = message.get("title", "untitled")
            safe_title = "".join(
                c for c in title[:50] if c.isalnum() or c in (" ", "-", "_")
            ).replace(" ", "_")
            filename = f"{write_date.strftime('%Y%m%d')}_{safe_title}.json"
            filepath = self._base_path + filename

            # JSON 직렬화
            data = {
                "title": message.get("title", ""),
                "writer": message.get("author", ""),
                "write_date": write_date.isoformat(),
                "category_id": message.get("category_id"),
                "category": message.get("category", ""),
                "content": message.get("content", "") or message.get("summary", ""),
                "link": message.get("link", ""),
                "keywords": message.get("keywords", []),
                "collected_at": message.get("collected_at", datetime.now().isoformat()),
            }
            json_data = json.dumps(data, ensure_ascii=False, indent=2)

            with client.write(filepath, encoding="utf-8", overwrite=True) as writer:
                writer.write(json_data)

            logger.info("HDFS 저장 성공: %s", filepath)
            return True

        except Exception as e:
            logger.error("HDFS 저장 실패: %s — %s", message.get("title", "")[:30], e)
            return False

    def close(self):
        """클라이언트를 정리한다."""
        self._client = None
