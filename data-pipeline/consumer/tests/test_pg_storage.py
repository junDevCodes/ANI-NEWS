"""PostgreSQLStorage 단위 테스트."""

import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock

_root = str(Path(__file__).resolve().parent.parent.parent)
if _root not in sys.path:
    sys.path.insert(0, _root)

from consumer.storage.pg_storage import PostgreSQLStorage


class PostgreSQLStorageTest(unittest.TestCase):
    """PostgreSQLStorage 동작 테스트."""

    def _make_storage_with_cursor(self, cursor):
        storage = PostgreSQLStorage(db_config={"host": "localhost"})
        conn = MagicMock()
        conn.cursor.return_value = cursor
        storage._get_connection = MagicMock(return_value=conn)
        return storage

    def test_중복_URL이면_None_반환(self):
        cursor = MagicMock()
        cursor.fetchone.return_value = None
        storage = self._make_storage_with_cursor(cursor)

        result = storage.save({"title": "중복 기사", "link": "https://news.test/1", "summary": "요약"})

        self.assertIsNone(result)
        cursor.close.assert_called_once()

    def test_정상_저장시_키워드까지_저장(self):
        cursor = MagicMock()
        # category 조회(None) -> source 조회(None) -> source insert -> article insert -> keyword 2회
        cursor.fetchone.side_effect = [None, None, (7,), (101,), (11,), (12,)]
        storage = self._make_storage_with_cursor(cursor)

        result = storage.save(
            {
                "title": "새 기사",
                "link": "https://news.test/2",
                "summary": "요약",
                "keywords": ["AI", "반도체"],
            }
        )

        self.assertIsInstance(result, int)
        self.assertGreater(result, 0)
        self.assertGreaterEqual(cursor.execute.call_count, 4)
        cursor.close.assert_called_once()

    def test_DB_오류는_예외_전파(self):
        cursor = MagicMock()
        cursor.execute.side_effect = RuntimeError("DB 오류")
        storage = self._make_storage_with_cursor(cursor)

        with self.assertRaises(RuntimeError):
            storage.save({"title": "실패 기사", "link": "https://news.test/3", "summary": "요약"})

        cursor.close.assert_called_once()

    def test_발행일_Z_포맷_파싱(self):
        storage = PostgreSQLStorage(db_config={"host": "localhost"})
        parsed = storage._parse_write_date("2026-02-06T10:00:00Z")

        self.assertIsNotNone(parsed.tzinfo)
        self.assertEqual(parsed.year, 2026)

    def test_발행일_RFC822_파싱(self):
        storage = PostgreSQLStorage(db_config={"host": "localhost"})
        parsed = storage._parse_write_date("Fri, 06 Feb 2026 10:00:00 +0900")

        self.assertIsNotNone(parsed.tzinfo)
        self.assertEqual(parsed.month, 2)

    def test_키워드_정규화_중복제거_및_제한(self):
        storage = PostgreSQLStorage(db_config={"host": "localhost"})
        keywords = storage._normalize_keywords(["AI", "ai", " 반도체 ", ""])

        self.assertEqual(keywords, ["AI", "반도체"])


if __name__ == "__main__":
    unittest.main()
