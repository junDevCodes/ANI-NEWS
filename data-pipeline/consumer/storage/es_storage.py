"""Elasticsearch storage backend for normalized news messages."""

from __future__ import annotations

import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional

_root = str(Path(__file__).resolve().parent.parent.parent)
if _root not in sys.path:
    sys.path.insert(0, _root)

from common.logger import get_logger

logger = get_logger("es_storage")


class ElasticsearchStorage:
    """Index news messages into Elasticsearch."""

    _TZ_SUFFIX_RE = re.compile(r"(Z|[+-]\d{2}:\d{2})$")

    def __init__(self, es_url: str = "http://localhost:9200", index_name: str = "news"):
        self._es_url = es_url
        self._index_name = index_name
        self._client = None

    def _get_client(self):
        """Lazily initialize ES client."""
        if self._client is None:
            try:
                from elasticsearch import Elasticsearch
            except ImportError as exc:
                raise RuntimeError(
                    "elasticsearch package is required. Install with: pip install elasticsearch"
                ) from exc

            self._client = Elasticsearch(self._es_url, request_timeout=10)
            if not self._client.ping():
                self._client = None
                raise RuntimeError(f"Elasticsearch connection failed: {self._es_url}")

        return self._client

    def _normalize_write_date(self, value: str) -> str:
        """Normalize input datetime text into an ES-safe format."""
        text = str(value or "").strip()
        if not text:
            return ""

        candidate = text
        if candidate.endswith("Z"):
            candidate = candidate[:-1] + "+00:00"

        try:
            parsed = datetime.fromisoformat(candidate)
            return parsed.strftime("%Y-%m-%d %H:%M:%S")
        except ValueError:
            pass

        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
            try:
                parsed = datetime.strptime(text, fmt)
                if fmt == "%Y-%m-%d":
                    return parsed.strftime("%Y-%m-%d 00:00:00")
                return parsed.strftime("%Y-%m-%d %H:%M:%S")
            except ValueError:
                continue

        # Last resort: normalize token shape so mapping parser has a chance.
        fallback = text.replace("T", " ")
        fallback = self._TZ_SUFFIX_RE.sub("", fallback).strip()
        if len(fallback) >= 19:
            return fallback[:19]
        return fallback

    def save(self, message: Dict, db_id: Optional[int] = None) -> bool:
        """Index a normalized message to Elasticsearch."""
        try:
            es = self._get_client()

            normalized_date = self._normalize_write_date(message.get("published", ""))

            doc = {
                "id": db_id,
                "title": message.get("title", ""),
                "summary": message.get("summary", ""),
                "content": message.get("content", "") or message.get("summary", ""),
                "writer": message.get("author", ""),
                "category_id": message.get("category_id"),
                "category_name": message.get("category", ""),
                "category_label": message.get("category_label", "") or message.get("category", ""),
                "source_name": message.get("source_name", ""),
                "keywords": message.get("keywords", []),
                "url": message.get("link", ""),
                "image_url": message.get("image_url", ""),
                "view_count": 0,
                "like_count": 0,
            }
            if normalized_date:
                doc["write_date"] = normalized_date

            kwargs = {"index": self._index_name, "document": doc}
            if db_id:
                kwargs["id"] = str(db_id)

            es.index(**kwargs)
            logger.info("ES index success: %s", message.get("title", "")[:40])
            return True

        except Exception as exc:
            logger.error("ES index failed: %s — %s", message.get("title", "")[:30], exc)
            return False

    def close(self):
        """Release client reference."""
        self._client = None

