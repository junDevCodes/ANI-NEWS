"""데이터 품질 검증기 단위 테스트."""

import sys
import unittest
from pathlib import Path

_root = str(Path(__file__).resolve().parent.parent.parent)
if _root not in sys.path:
    sys.path.insert(0, _root)

from quality.expectations import NEWS_ARTICLE_SUITE
from quality.validator import DataQualityValidator, ValidationResult


class ValidationResultTest(unittest.TestCase):
    """검증 결과 모델 테스트."""

    def test_빈_결과_점수_1(self):
        """expectation이 없으면 점수는 1.0이다"""
        result = ValidationResult("test")
        self.assertEqual(result.score, 1.0)

    def test_전체_통과_점수(self):
        """전체 통과 시 점수 1.0이다"""
        result = ValidationResult("test")
        result.total_expectations = 5
        result.passed = 5
        self.assertEqual(result.score, 1.0)
        self.assertTrue(result.success)

    def test_부분_통과_점수(self):
        """3/5 통과 시 점수 0.6이다"""
        result = ValidationResult("test")
        result.total_expectations = 5
        result.passed = 3
        result.failed = 2
        self.assertAlmostEqual(result.score, 0.6)
        self.assertFalse(result.success)

    def test_to_dict(self):
        """딕셔너리 변환이 올바르다"""
        result = ValidationResult("test_suite")
        result.total_expectations = 3
        result.passed = 2
        result.failed = 1
        d = result.to_dict()
        self.assertEqual(d["suite_name"], "test_suite")
        self.assertEqual(d["total"], 3)
        self.assertEqual(d["passed"], 2)
        self.assertFalse(d["success"])


class ValidatorEvaluationTest(unittest.TestCase):
    """개별 Expectation 평가 로직 테스트."""

    def setUp(self):
        self.validator = DataQualityValidator()
        self.articles = [
            {
                "id": 1,
                "title": "테스트 기사 제목 하나",
                "url": "https://news.test/1",
                "category": "IT_science",
                "write_date": "2026-02-06T10:00:00",
                "content": "본문 내용",
            },
            {
                "id": 2,
                "title": "테스트 기사 제목 둘",
                "url": "https://news.test/2",
                "category": "economy",
                "write_date": "2026-02-06T11:00:00",
                "content": "본문 내용 2",
            },
            {
                "id": 3,
                "title": "테스트 기사 제목 셋",
                "url": "https://news.test/3",
                "category": "sports",
                "write_date": "2026-02-06T12:00:00",
                "content": "본문 내용 3",
            },
        ]

    def test_컬럼_존재_검증_통과(self):
        """존재하는 컬럼 검증이 통과한다"""
        passed, _ = self.validator._evaluate_expectation(
            self.articles, "expect_column_to_exist", {"column": "title"}
        )
        self.assertTrue(passed)

    def test_컬럼_존재_검증_실패(self):
        """존재하지 않는 컬럼 검증이 실패한다"""
        passed, _ = self.validator._evaluate_expectation(
            self.articles, "expect_column_to_exist", {"column": "nonexistent"}
        )
        self.assertFalse(passed)

    def test_NOT_NULL_검증_통과(self):
        """모든 값이 NOT NULL이면 통과한다"""
        passed, detail = self.validator._evaluate_expectation(
            self.articles,
            "expect_column_values_to_not_be_null",
            {"column": "title", "mostly": 0.99},
        )
        self.assertTrue(passed)
        self.assertEqual(detail["ratio"], 1.0)

    def test_URL_형식_검증_통과(self):
        """https URL이면 통과한다"""
        passed, _ = self.validator._evaluate_expectation(
            self.articles,
            "expect_column_values_to_match_regex",
            {"column": "url", "regex": r"^https?://", "mostly": 0.99},
        )
        self.assertTrue(passed)

    def test_카테고리_값_집합_검증_통과(self):
        """유효한 카테고리만 있으면 통과한다"""
        from quality.expectations import VALID_CATEGORIES

        passed, _ = self.validator._evaluate_expectation(
            self.articles,
            "expect_column_values_to_be_in_set",
            {"column": "category", "value_set": VALID_CATEGORIES, "mostly": 0.95},
        )
        self.assertTrue(passed)

    def test_유니크_검증_통과(self):
        """고유 URL이면 통과한다"""
        passed, _ = self.validator._evaluate_expectation(
            self.articles,
            "expect_column_values_to_be_unique",
            {"column": "url", "mostly": 0.98},
        )
        self.assertTrue(passed)

    def test_유니크_검증_실패(self):
        """중복 URL이 있으면 실패한다"""
        dup_articles = self.articles + [
            {"id": 4, "title": "중복", "url": "https://news.test/1", "category": "IT_science"},
        ]
        passed, _ = self.validator._evaluate_expectation(
            dup_articles,
            "expect_column_values_to_be_unique",
            {"column": "url", "mostly": 0.99},
        )
        self.assertFalse(passed)

    def test_행_수_범위_검증(self):
        """행 수가 범위 내면 통과한다"""
        passed, _ = self.validator._evaluate_expectation(
            self.articles,
            "expect_table_row_count_to_be_between",
            {"min_value": 1, "max_value": 10},
        )
        self.assertTrue(passed)

    def test_행_수_범위_초과(self):
        """행 수가 범위 밖이면 실패한다"""
        passed, _ = self.validator._evaluate_expectation(
            self.articles,
            "expect_table_row_count_to_be_between",
            {"min_value": 10, "max_value": 5000},
        )
        self.assertFalse(passed)

    def test_전체_suite_검증(self):
        """전체 Bronze suite를 적용하여 결과를 반환한다"""
        # 행 수 범위(10~5000) 때문에 3건이면 실패가 포함됨
        result = self.validator.validate_articles(self.articles, NEWS_ARTICLE_SUITE)
        self.assertIsInstance(result, ValidationResult)
        self.assertGreater(result.total_expectations, 0)
        # row_count 실패(3건 < 10건 최소) 때문에 failed > 0
        self.assertGreater(result.failed, 0)

    def test_빈_기사_검증(self):
        """빈 기사 목록은 기본 결과를 반환한다"""
        result = self.validator.validate_articles([], NEWS_ARTICLE_SUITE)
        self.assertEqual(result.total_expectations, 0)

    def test_문자열_길이_검증(self):
        """제목 길이 범위 검증이 동작한다"""
        passed, _ = self.validator._evaluate_expectation(
            self.articles,
            "expect_column_value_lengths_to_be_between",
            {"column": "title", "min_value": 5, "max_value": 300},
        )
        self.assertTrue(passed)


if __name__ == "__main__":
    unittest.main()
