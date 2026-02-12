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
        self.assertEqual("IT_science", call["document"]["category_code"])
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

    # ============================================================
    # category_code 필드 검증
    # ============================================================

    def test_category_code_필드가_ES문서에_포함됨(self):
        """category_code 필드가 ES 문서에 올바르게 저장되어야 한다."""
        ok = self.storage.save(
            {
                "title": "경제 기사",
                "summary": "요약",
                "content": "본문",
                "author": "기자",
                "published": "2025-10-10T10:00:00",
                "category": "economy",
                "category_label": "경제",
                "source_name": "테스트",
                "keywords": [],
                "link": "https://news.test/cat1",
            },
            db_id=100,
        )
        self.assertTrue(ok)
        doc = self.fake_client.calls[-1]["document"]
        # category_code와 category_name 모두 canonical code 저장
        self.assertEqual("economy", doc["category_code"])
        self.assertEqual("economy", doc["category_name"])
        self.assertEqual("경제", doc["category_label"])

    def test_category_code_빈_카테고리시_빈문자열(self):
        """카테고리 미지정 시 category_code는 빈 문자열이어야 한다."""
        ok = self.storage.save(
            {
                "title": "분류없는 기사",
                "summary": "요약",
                "content": "본문",
                "author": "",
                "published": "",
                "category": "",
                "keywords": [],
                "link": "https://news.test/cat2",
            }
        )
        self.assertTrue(ok)
        doc = self.fake_client.calls[-1]["document"]
        self.assertEqual("", doc["category_code"])

    # ============================================================
    # 임베딩 벡터 저장 검증
    # ============================================================

    def test_임베딩_벡터가_ES문서에_포함됨(self):
        """embedding 파라미터 전달 시 ES 문서에 dense_vector로 저장되어야 한다."""
        fake_embedding = [0.1] * 1536
        ok = self.storage.save(
            {
                "title": "임베딩 포함 기사",
                "summary": "요약",
                "content": "본문",
                "author": "",
                "published": "2025-10-10",
                "category": "IT_science",
                "category_label": "IT/과학",
                "source_name": "테스트",
                "keywords": ["AI"],
                "link": "https://news.test/emb1",
            },
            db_id=200,
            embedding=fake_embedding,
        )
        self.assertTrue(ok)
        doc = self.fake_client.calls[-1]["document"]
        self.assertIn("embedding", doc)
        self.assertEqual(1536, len(doc["embedding"]))
        self.assertAlmostEqual(0.1, doc["embedding"][0])

    def test_임베딩_미제공시_ES문서에_포함안됨(self):
        """embedding=None이면 ES 문서에 embedding 필드가 없어야 한다."""
        ok = self.storage.save(
            {
                "title": "임베딩 없는 기사",
                "summary": "요약",
                "content": "본문",
                "author": "",
                "published": "2025-10-10",
                "category": "society",
                "keywords": [],
                "link": "https://news.test/emb2",
            },
            db_id=201,
            embedding=None,
        )
        self.assertTrue(ok)
        doc = self.fake_client.calls[-1]["document"]
        self.assertNotIn("embedding", doc)

    def test_빈_임베딩_리스트는_저장안됨(self):
        """빈 리스트 임베딩은 ES 문서에 포함되지 않아야 한다."""
        ok = self.storage.save(
            {
                "title": "빈 임베딩",
                "summary": "",
                "content": "",
                "author": "",
                "published": "",
                "category": "",
                "keywords": [],
                "link": "https://news.test/emb3",
            },
            embedding=[],
        )
        self.assertTrue(ok)
        doc = self.fake_client.calls[-1]["document"]
        self.assertNotIn("embedding", doc)


if __name__ == "__main__":
    unittest.main()

