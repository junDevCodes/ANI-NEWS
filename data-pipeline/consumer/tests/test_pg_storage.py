"""PostgreSQLStorage 단위 테스트."""

import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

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
        # category_mapping 함수들은 모킹하지 않고 실제 로직/또는 별도 패치
        return storage

    def test_중복_URL이면_None_반환(self):
        cursor = MagicMock()
        # INSERT RETURNING id -> None (중복)
        # SELECT id -> None (없음? 아니, 중복이면 있어야 함)
        # 로직: INSERT 실패 -> SELECT id -> 있으면 id 반환, 없으면 None
        
        # 1. INSERT 실패 (None)
        # 2. SELECT id 실패 (None) -> 중복이지만 DB에 없으면 None 반환
        cursor.fetchone.side_effect = [None, None]
        storage = self._make_storage_with_cursor(cursor)
        
        # 의존성 모킹: 커서 호출을 소비하지 않도록
        storage._resolve_category_id = MagicMock(return_value=None)
        storage._resolve_source_id = MagicMock(return_value=None)

        result = storage.save({"title": "중복 기사", "link": "https://news.test/1", "summary": "요약"})

        self.assertIsNone(result)
        executed_sql = [args[0] for args, _kwargs in cursor.execute.call_args_list]
        self.assertTrue(any("canonical_url" in sql for sql in executed_sql))

    def test_중복_URL이면_업데이트_수행(self):
        cursor = MagicMock()
        # 1. INSERT 실패 (None)
        # 2. SELECT id 성공 (42)
        # 3. UPDATE 실행 (카테고리/소스가 제공되었으므로)
        cursor.fetchone.side_effect = [None, (42,)]
        storage = self._make_storage_with_cursor(cursor)

        # _resolve_category_id, _resolve_source_id 모킹
        storage._resolve_category_id = MagicMock(return_value=123)
        storage._resolve_source_id = MagicMock(return_value=456)
        
        # save 호출 시 category, source_name 제공
        result = storage.save({
            "title": "중복 기사", 
            "link": "https://news.test/dup", 
            "summary": "요약",
            "category": "사회",       # 카테고리 ID 리졸브 유발
            "source_name": "매체",     # 소스 ID 리졸브 유발
        })

        self.assertEqual(result, 42)
        
        # UPDATE 문이 실행되었는지 확인
        executed_sql = [args[0] for args, _kwargs in cursor.execute.call_args_list]
        self.assertTrue(
            any("UPDATE mynews_article" in sql for sql in executed_sql),
            "중복 URL이면서 카테고리/소스가 있으면 UPDATE가 실행되어야 함"
        )

    def test_정상_저장_시_ID_반환(self):
        cursor = MagicMock()
        # 1. INSERT 성공 (id=100)
        # 2. 키워드 저장 관련 (keyword fetch -> None -> ID 반환 등)
        # 여기서는 단순화하여 저장 성공 시나리오만
        cursor.fetchone.side_effect = [(100,), (1,)] # article_id, keyword_id...
        storage = self._make_storage_with_cursor(cursor)
        
        storage._resolve_category_id = MagicMock(return_value=1)
        storage._resolve_source_id = MagicMock(return_value=1)
        storage._normalize_keywords = MagicMock(return_value=[])

        result = storage.save({"title": "정상 기사", "link": "https://news.test/new", "summary": "요약"})
        
        self.assertEqual(result, 100)

    @patch("consumer.storage.pg_storage.normalize_category")
    @patch("consumer.storage.pg_storage.category_code_candidates")
    def test_카테고리_ID_해결_로직(self, mock_candidates, mock_normalize):
        # 후보군이 있고 DB에서 첫 번째 후보군 매칭 실패, 두 번째 성공 시나리오
        cursor = MagicMock()
        
        # normalize 결과
        mock_normalize.return_value = {"code": "IT_Science", "label": "IT/과학"}
        # 후보군
        mock_candidates.return_value = ["IT_Science", "Social"]
        
        # 1. SELECT (IT_Science) -> None
        # 2. SELECT (Social) -> None
        # 3. INSERT (IT_Science) -> (999,)
        cursor.execute.side_effect = [None, None, None] # execute 반환값은 중요X, fetchone이 중요
        cursor.fetchone.side_effect = [None, None, (999,)] 
        
        storage = PostgreSQLStorage(db_config={"host": "localhost"})
        cat_id = storage._resolve_category_id(cursor, "IT")
        
        self.assertEqual(cat_id, 999)

    def test_도메인_www_정규화(self):
        storage = PostgreSQLStorage(db_config={"host": "localhost"})
        self.assertEqual(
            storage._extract_domain("https://www.hankyung.com/article/1"),
            "hankyung.com",
        )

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


if __name__ == "__main__":
    unittest.main()
