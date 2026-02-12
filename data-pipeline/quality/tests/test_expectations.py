"""데이터 품질 Expectation Suite 단위 테스트."""

import sys
import unittest
from pathlib import Path

_root = str(Path(__file__).resolve().parent.parent.parent)
if _root not in sys.path:
    sys.path.insert(0, _root)

from quality.expectations import (
    NEWS_ARTICLE_SUITE,
    SILVER_ARTICLE_SUITE,
    VALID_CATEGORIES,
)


class ExpectationsSuiteTest(unittest.TestCase):
    """Expectation Suite 구조를 검증한다."""

    def test_유효_카테고리_8개(self):
        """8개 카테고리 코드가 정의되어 있다"""
        self.assertEqual(len(VALID_CATEGORIES), 8)
        self.assertIn("IT_science", VALID_CATEGORIES)
        self.assertIn("economy", VALID_CATEGORIES)
        self.assertIn("entertainment", VALID_CATEGORIES)

    def test_bronze_suite_이름(self):
        """Bronze suite 이름이 올바르다"""
        self.assertEqual(
            NEWS_ARTICLE_SUITE["expectation_suite_name"],
            "news_article_quality",
        )

    def test_bronze_suite_expectations_존재(self):
        """Bronze suite에 expectations가 있다"""
        self.assertGreater(len(NEWS_ARTICLE_SUITE["expectations"]), 0)

    def test_bronze_suite_필수_컬럼_검증(self):
        """Bronze suite에 title, url, category 컬럼 존재 검증이 있다"""
        exp_types = [
            (e["expectation_type"], e["kwargs"].get("column"))
            for e in NEWS_ARTICLE_SUITE["expectations"]
            if e["expectation_type"] == "expect_column_to_exist"
        ]
        columns = [col for _, col in exp_types]
        self.assertIn("title", columns)
        self.assertIn("url", columns)
        self.assertIn("category", columns)

    def test_bronze_suite_row_count_범위(self):
        """Bronze suite에 row count 범위 검증이 있다"""
        row_count_exp = [
            e for e in NEWS_ARTICLE_SUITE["expectations"]
            if e["expectation_type"] == "expect_table_row_count_to_be_between"
        ]
        self.assertEqual(len(row_count_exp), 1)
        self.assertEqual(row_count_exp[0]["kwargs"]["min_value"], 10)
        self.assertEqual(row_count_exp[0]["kwargs"]["max_value"], 5000)

    def test_silver_suite_이름(self):
        """Silver suite 이름이 올바르다"""
        self.assertEqual(
            SILVER_ARTICLE_SUITE["expectation_suite_name"],
            "silver_article_quality",
        )

    def test_silver_suite_write_date_컬럼(self):
        """Silver suite에 write_date 컬럼 검증이 있다"""
        columns = [
            e["kwargs"]["column"]
            for e in SILVER_ARTICLE_SUITE["expectations"]
            if e["expectation_type"] == "expect_column_to_exist"
        ]
        self.assertIn("write_date", columns)

    def test_silver_suite_url_유니크_강화(self):
        """Silver suite에서 URL 유니크 검증이 mostly=1.0이다"""
        unique_exps = [
            e for e in SILVER_ARTICLE_SUITE["expectations"]
            if e["expectation_type"] == "expect_column_values_to_be_unique"
        ]
        self.assertTrue(len(unique_exps) > 0)
        # Silver에서는 mostly 미지정 = 1.0 (기본값)
        self.assertNotIn("mostly", unique_exps[0]["kwargs"])


if __name__ == "__main__":
    unittest.main()
