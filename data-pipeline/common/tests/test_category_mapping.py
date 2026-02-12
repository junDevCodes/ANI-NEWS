"""카테고리 매핑 유틸 테스트."""

import sys
import unittest
from pathlib import Path

_root = str(Path(__file__).resolve().parent.parent.parent)
if _root not in sys.path:
    sys.path.insert(0, _root)

from common.category_mapping import category_code_candidates, normalize_category


class CategoryMappingTest(unittest.TestCase):
    def test_alias_to_canonical_code(self):
        self.assertEqual(normalize_category("증권")["code"], "economy")
        self.assertEqual(normalize_category("IT·과학")["code"], "IT_science")
        self.assertEqual(normalize_category("라이프스타일")["code"], "lifestyle")

    def test_alias_to_label(self):
        self.assertEqual(normalize_category("증권")["label"], "경제")
        self.assertEqual(normalize_category("IT_과학")["label"], "IT/과학")

    def test_candidates_include_legacy_codes(self):
        candidates = category_code_candidates("증권")
        self.assertIn("economy", candidates)
        self.assertIn("증권", candidates)
        self.assertIn("경제", candidates)


if __name__ == "__main__":
    unittest.main()
