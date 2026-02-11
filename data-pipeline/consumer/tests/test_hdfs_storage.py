"""Unit tests for HDFSStorage."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path
from typing import Dict

_root = str(Path(__file__).resolve().parent.parent.parent)
if _root not in sys.path:
    sys.path.insert(0, _root)

from consumer.storage.hdfs_storage import HDFSStorage


class _WriterContext:
    def __init__(self, client, path: str):
        self._client = client
        self._path = path

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def write(self, value: str) -> None:
        self._client.files[self._path] = value


class _FakeHdfsClient:
    def __init__(self):
        self.files: Dict[str, str] = {}

    def status(self, path: str, strict: bool = False):
        if path in self.files:
            return {"type": "FILE"}
        return None

    def write(self, path: str, encoding: str = "utf-8", overwrite: bool = False):
        if not overwrite and path in self.files:
            raise RuntimeError("File exists")
        self.files[path] = ""
        return _WriterContext(self, path)


class HDFSStorageTest(unittest.TestCase):
    def setUp(self):
        self.client = _FakeHdfsClient()
        self.storage = HDFSStorage()
        self.storage._get_client = lambda: self.client

    def test_save_includes_source_name_and_file_id(self):
        result = self.storage.save(
            {
                "title": "Test title",
                "author": "Writer A",
                "source_name": "Test News",
                "published": "2026-02-05T09:00:00",
                "category": "IT_science",
                "content": "Body",
                "link": "https://news.test/1",
                "keywords": ["AI"],
            }
        )

        self.assertTrue(result["ok"])
        self.assertFalse(result["collision_resolved"])
        self.assertIn("file_id", result)
        self.assertEqual(8, len(result["file_id"]))

        payload = json.loads(self.client.files[result["path"]])
        self.assertEqual(payload["source_name"], "Test News")
        self.assertEqual(payload["writer"], "Writer A")
        self.assertEqual(payload["file_id"], result["file_id"])

    def test_same_title_and_date_with_different_links_creates_two_files(self):
        msg1 = {
            "title": "Same title",
            "published": "2025-10-10T10:00:00",
            "link": "https://news.test/a",
        }
        msg2 = {
            "title": "Same title",
            "published": "2025-10-10T10:00:00",
            "link": "https://news.test/b",
        }

        res1 = self.storage.save(msg1)
        res2 = self.storage.save(msg2)

        self.assertTrue(res1["ok"])
        self.assertTrue(res2["ok"])
        self.assertNotEqual(res1["path"], res2["path"])
        self.assertEqual(2, len(self.client.files))

    def test_slugify_title_collapses_repeated_underscores(self):
        slug = self.storage._slugify_title("  !@!   hello__world  ")
        self.assertNotIn("__", slug)
        self.assertFalse(slug.startswith("_"))
        self.assertFalse(slug.endswith("_"))

    def test_slugify_title_falls_back_to_untitled(self):
        slug = self.storage._slugify_title("!!!@@@###")
        self.assertEqual("untitled", slug)

    def test_collision_resolves_with_fallback_file_id(self):
        msg = {
            "title": "Duplicate title",
            "published": "2025-10-10T09:00:00",
            "link": "https://news.test/duplicate",
        }

        first = self.storage.save(msg)
        second = self.storage.save(msg)

        self.assertTrue(first["ok"])
        self.assertTrue(second["ok"])
        self.assertNotEqual(first["path"], second["path"])
        self.assertTrue(second["collision_resolved"])
        self.assertGreaterEqual(len(second["file_id"]), 12)
        self.assertEqual(2, len(self.client.files))

    def test_slugify_removes_trailing_date_time_tokens(self):
        slug = self.storage._slugify_title("market update 2025-10-10 1839")
        self.assertEqual("market_update", slug)

        slug2 = self.storage._slugify_title("market_update_20251010_183930")
        self.assertEqual("market_update", slug2)

    def test_slugify_keeps_non_trailing_date_tokens(self):
        slug = self.storage._slugify_title("2025-10-10 outlook report")
        self.assertEqual("2025-10-10_outlook_report", slug)


if __name__ == "__main__":
    unittest.main()

