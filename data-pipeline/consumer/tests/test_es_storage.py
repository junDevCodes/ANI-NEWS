"""Unit tests for ElasticsearchStorage date normalization."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

_root = str(Path(__file__).resolve().parent.parent.parent)
if _root not in sys.path:
    sys.path.insert(0, _root)

from consumer.storage.es_storage import ElasticsearchStorage


class _FakeEsClient:
    def __init__(self):
        self.calls = []

    def index(self, **kwargs):
        self.calls.append(kwargs)


class ElasticsearchStorageTest(unittest.TestCase):
    def setUp(self):
        self.storage = ElasticsearchStorage(es_url="http://test:9200", index_name="news")
        self.fake_client = _FakeEsClient()
        self.storage._get_client = lambda: self.fake_client

    def test_normalize_write_date_iso_t_format(self):
        self.assertEqual(
            "2025-10-10 19:37:32",
            self.storage._normalize_write_date("2025-10-10T19:37:32"),
        )

    def test_normalize_write_date_iso_with_timezone(self):
        self.assertEqual(
            "2025-10-10 19:37:32",
            self.storage._normalize_write_date("2025-10-10T19:37:32+09:00"),
        )
        self.assertEqual(
            "2025-10-10 19:37:32",
            self.storage._normalize_write_date("2025-10-10T19:37:32Z"),
        )

    def test_normalize_write_date_fallback(self):
        value = self.storage._normalize_write_date("2025-10-10T19:37:32.123+09:00")
        self.assertEqual("2025-10-10 19:37:32", value)

    def test_save_uses_normalized_write_date(self):
        ok = self.storage.save(
            {
                "title": "sample",
                "summary": "summary",
                "content": "content",
                "author": "writer",
                "published": "2025-10-10T19:37:32",
                "category": "IT_science",
                "category_label": "IT/과학",
                "source_name": "source",
                "keywords": ["a"],
                "link": "https://news.test/1",
            },
            db_id=123,
        )

        self.assertTrue(ok)
        self.assertEqual(1, len(self.fake_client.calls))
        call = self.fake_client.calls[0]
        self.assertEqual("news", call["index"])
        self.assertEqual("123", call["id"])
        self.assertEqual("2025-10-10 19:37:32", call["document"]["write_date"])
        self.assertEqual("IT_science", call["document"]["category_name"])
        self.assertEqual("IT/과학", call["document"]["category_label"])

    def test_save_without_published_omits_write_date(self):
        ok = self.storage.save(
            {
                "title": "sample",
                "summary": "summary",
                "content": "content",
                "author": "writer",
                "published": "",
                "category": "IT_science",
                "source_name": "source",
                "keywords": [],
                "link": "https://news.test/2",
            }
        )
        self.assertTrue(ok)
        call = self.fake_client.calls[-1]
        self.assertNotIn("write_date", call["document"])

    def test_save_without_category_label_uses_category_code(self):
        ok = self.storage.save(
            {
                "title": "sample",
                "summary": "summary",
                "content": "content",
                "author": "writer",
                "published": "2025-10-10",
                "category": "economy",
                "keywords": [],
                "link": "https://news.test/3",
            }
        )
        self.assertTrue(ok)
        call = self.fake_client.calls[-1]
        self.assertEqual("economy", call["document"]["category_name"])
        self.assertEqual("economy", call["document"]["category_label"])


if __name__ == "__main__":
    unittest.main()

