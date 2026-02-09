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


if __name__ == "__main__":
    unittest.main()
