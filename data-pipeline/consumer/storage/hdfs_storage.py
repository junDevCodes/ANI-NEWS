"""HDFS archive backend for news messages."""

from __future__ import annotations

import hashlib
import json
import re
import sys
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

_root = str(Path(__file__).resolve().parent.parent.parent)
if _root not in sys.path:
    sys.path.insert(0, _root)

from common.logger import get_logger

logger = get_logger("hdfs_storage")


class HDFSStorage:
    """Persist normalized news messages to HDFS as JSON files."""

    _FILE_ID_LENGTHS: List[int] = [8, 12, 16]
    _MAX_WRITE_ATTEMPTS: int = 5
    _MAX_TITLE_LENGTH: int = 50
    _DATE_TOKEN_RE = re.compile(r"^(?:\d{4}-\d{2}-\d{2}|\d{8})$")
    _TIME_TOKEN_RE = re.compile(r"^(?:\d{4}|\d{6})$")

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
        """Return lazy-initialized HDFS client."""
        if self._client is None:
            try:
                from hdfs import InsecureClient
            except ImportError as exc:
                raise RuntimeError("hdfs package is required. Install with: pip install hdfs") from exc

            from urllib.parse import urlparse, urlunparse
            import requests

            parsed_url = urlparse(self._hdfs_url)
            namenode_host = parsed_url.hostname or "localhost"
            _LOCAL = ("localhost", "127.0.0.1", namenode_host)

            class _RedirectRewriteSession(requests.Session):
                """Docker 내부 DataNode 호스트명을 외부 접근 가능한 호스트로 재작성."""
                def send(self, request, **kwargs):
                    p = urlparse(request.url)
                    if p.hostname and p.hostname not in _LOCAL:
                        request.url = urlunparse(
                            p._replace(netloc=f"{namenode_host}:{p.port or 9864}")
                        )
                    return super().send(request, **kwargs)

            self._client = InsecureClient(
                self._hdfs_url, user=self._hdfs_user,
                session=_RedirectRewriteSession(),
            )

        return self._client

    def _parse_write_date(self, message: Dict[str, Any]) -> datetime:
        published = message.get("published")
        if not published:
            return datetime.now()

        text = str(published).strip()
        if not text:
            return datetime.now()

        # Support both "...Z" and offset-aware ISO strings.
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"

        try:
            return datetime.fromisoformat(text)
        except (TypeError, ValueError):
            return datetime.now()

    def _slugify_title(self, title: Any) -> str:
        normalized = unicodedata.normalize("NFKC", str(title or ""))
        allowed = "".join(c for c in normalized if c.isalnum() or c in (" ", "-", "_"))
        compact = re.sub(r"[\s_]+", "_", allowed).strip("_")
        compact = self._strip_trailing_datetime_tokens(compact)
        if not compact:
            return "untitled"
        compact = compact[: self._MAX_TITLE_LENGTH].strip("_")
        compact = self._strip_trailing_datetime_tokens(compact)
        return compact or "untitled"

    def _is_date_token(self, token: str) -> bool:
        return bool(self._DATE_TOKEN_RE.fullmatch(token))

    def _is_time_token(self, token: str) -> bool:
        return bool(self._TIME_TOKEN_RE.fullmatch(token))

    def _strip_trailing_datetime_tokens(self, slug: str) -> str:
        """Strip trailing date/time tokens from slugified titles.

        Examples:
        - "..._2025-10-10_1839" -> "..."
        - "..._20251010_183930" -> "..."
        """
        parts = [part for part in slug.split("_") if part]
        if not parts:
            return ""

        while parts:
            if (
                len(parts) >= 2
                and self._is_date_token(parts[-2])
                and self._is_time_token(parts[-1])
            ):
                parts = parts[:-2]
                continue
            if self._is_date_token(parts[-1]) or self._is_time_token(parts[-1]):
                parts = parts[:-1]
                continue
            break

        return "_".join(parts).strip("_")

    def _identity_key(self, message: Dict[str, Any]) -> str:
        link = str(message.get("link") or "").strip()
        if link:
            return link

        title = str(message.get("title") or "").strip()
        published = str(message.get("published") or "").strip()
        return f"{title}|{published}"

    def _hash_text(self, text: str, length: int) -> str:
        return hashlib.sha256(text.encode("utf-8")).hexdigest()[:length]

    def _build_file_id(self, identity_key: str, attempt: int, message: Dict[str, Any]) -> str:
        if attempt < len(self._FILE_ID_LENGTHS):
            return self._hash_text(identity_key, self._FILE_ID_LENGTHS[attempt])

        base_id = self._hash_text(identity_key, self._FILE_ID_LENGTHS[-1])
        salt = (
            f"{identity_key}|{message.get('collected_at', '')}|{message.get('published', '')}|"
            f"{message.get('title', '')}|{attempt}|{datetime.now().isoformat()}"
        )
        suffix = self._hash_text(salt, 4)
        return f"{base_id}{suffix}"

    def _build_filename(self, write_date: datetime, slug_title: str, file_id: str) -> str:
        return f"{write_date.strftime('%Y%m%d')}_{slug_title}_{file_id}.json"

    def save(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """Save a message to HDFS.

        Returns:
            Dict with keys:
            - ok: bool
            - path: str (when ok=True)
            - file_id: str (when ok=True)
            - collision_resolved: bool
            - error: str (when ok=False)
        """
        try:
            client = self._get_client()
            write_date = self._parse_write_date(message)
            slug_title = self._slugify_title(message.get("title"))
            identity_key = self._identity_key(message)

            payload = {
                "title": message.get("title", ""),
                "writer": message.get("author", ""),
                "source_name": message.get("source_name", ""),
                "write_date": write_date.isoformat(),
                "category_id": message.get("category_id"),
                "category": message.get("category", ""),
                "content": message.get("content", "") or message.get("summary", ""),
                "link": message.get("link", ""),
                "image_url": message.get("image_url", ""),
                "keywords": message.get("keywords", []),
                "collected_at": message.get("collected_at", datetime.now().isoformat()),
            }

            collision_resolved = False
            selected_path = ""
            selected_file_id = ""

            for attempt in range(self._MAX_WRITE_ATTEMPTS):
                file_id = self._build_file_id(identity_key, attempt, message)
                filename = self._build_filename(write_date, slug_title, file_id)
                filepath = self._base_path + filename

                if client.status(filepath, strict=False) is not None:
                    collision_resolved = True
                    logger.warning(
                        "filename collision detected, fallback key used: path=%s attempt=%d",
                        filepath,
                        attempt + 1,
                    )
                    continue

                payload["file_id"] = file_id
                json_data = json.dumps(payload, ensure_ascii=False, indent=2)

                try:
                    with client.write(filepath, encoding="utf-8", overwrite=False) as writer:
                        writer.write(json_data)
                except Exception as exc:
                    if "exist" in str(exc).lower():
                        collision_resolved = True
                        logger.warning(
                            "filename collision detected during write, retrying: path=%s attempt=%d",
                            filepath,
                            attempt + 1,
                        )
                        continue
                    raise

                selected_path = filepath
                selected_file_id = file_id
                break

            if not selected_path:
                raise RuntimeError(
                    f"failed to allocate unique HDFS filename after {self._MAX_WRITE_ATTEMPTS} attempts"
                )

            logger.info("HDFS 저장 성공: %s", selected_path)
            return {
                "ok": True,
                "path": selected_path,
                "file_id": selected_file_id,
                "collision_resolved": collision_resolved,
            }

        except Exception as exc:
            logger.error("HDFS 저장 실패: %s -> %s", str(message.get("title", ""))[:30], exc)
            return {
                "ok": False,
                "path": "",
                "file_id": "",
                "collision_resolved": False,
                "error": str(exc),
            }

    def close(self):
        """Release client reference."""
        self._client = None
