"""메시지 스키마 검증 테스트."""

import sys
import unittest
from pathlib import Path

_root = str(Path(__file__).resolve().parent.parent.parent)
if _root not in sys.path:
    sys.path.insert(0, _root)

from common.message_schema import MessageValidationError, normalize_message


class MessageSchemaTest(unittest.TestCase):
    def test_필수필드_누락시_예외(self):
        with self.assertRaises(MessageValidationError):
            normalize_message({"title": "제목만 있음"})

    def test_URL_스킴_검증(self):
        with self.assertRaises(MessageValidationError):
            normalize_message({"title": "제목", "link": "javascript:alert(1)"})

    def test_키워드_정규화(self):
        message = normalize_message(
            {
                "title": "제목",
                "link": "https://example.com/news/1",
                "keywords": ["AI", "ai", "  반도체  "],
            }
        )
        self.assertEqual(message["keywords"], ["AI", "반도체"])

    def test_카테고리_정규화_증권_to_economy(self):
        message = normalize_message(
            {
                "title": "제목",
                "link": "https://example.com/news/2",
                "category": "증권",
            }
        )
        self.assertEqual(message["category"], "economy")
        self.assertEqual(message["category_label"], "경제")

    def test_카테고리_정규화_it_과학_alias(self):
        message = normalize_message(
            {
                "title": "제목",
                "link": "https://example.com/news/3",
                "category": "IT·과학",
            }
        )
        self.assertEqual(message["category"], "IT_science")
        self.assertEqual(message["category_label"], "IT/과학")

    def test_canonical_url_정규화(self):
        message = normalize_message(
            {
                "title": "제목",
                "link": "https://www.example.com/news/3/?utm_source=test&b=2&a=1#section",
            }
        )
        self.assertEqual(message["canonical_url"], "https://example.com/news/3?a=1&b=2")


if __name__ == "__main__":
    unittest.main()
