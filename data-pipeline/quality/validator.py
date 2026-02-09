"""데이터 품질 검증 실행기.

Expectation Suite을 PostgreSQL 데이터에 적용하여 품질 점수를 산출한다.
Great Expectations가 미설치된 환경에서는 간단한 규칙 기반 검증으로 대체한다.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

_root = str(Path(__file__).resolve().parent.parent)
if _root not in sys.path:
    sys.path.insert(0, _root)

from common.logger import get_logger
from quality.expectations import NEWS_ARTICLE_SUITE, VALID_CATEGORIES

logger = get_logger("data_quality_validator")


class ValidationResult:
    """단일 검증 실행 결과."""

    def __init__(self, suite_name: str):
        self.suite_name = suite_name
        self.total_expectations: int = 0
        self.passed: int = 0
        self.failed: int = 0
        self.details: List[Dict[str, Any]] = []

    @property
    def score(self) -> float:
        """품질 점수 (0~1)를 반환한다."""
        if self.total_expectations == 0:
            return 1.0
        return self.passed / self.total_expectations

    @property
    def success(self) -> bool:
        return self.failed == 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "suite_name": self.suite_name,
            "total": self.total_expectations,
            "passed": self.passed,
            "failed": self.failed,
            "score": round(self.score, 4),
            "success": self.success,
            "details": self.details,
        }


class DataQualityValidator:
    """데이터 품질 검증기.

    PostgreSQL에서 기사 데이터를 조회하여 Expectation Suite를 적용한다.
    """

    def __init__(self, db_config: Optional[Dict] = None):
        self._db_config = db_config or {}

    def _get_connection(self):
        """PostgreSQL 연결을 생성한다."""
        import psycopg2

        return psycopg2.connect(
            host=self._db_config.get("host", "localhost"),
            port=self._db_config.get("port", "5432"),
            database=self._db_config.get("name", "custom_news"),
            user=self._db_config.get("user", "ssafy"),
            password=self._db_config.get("password", "ssafy"),
        )

    def fetch_articles(self, report_date: str) -> List[Dict]:
        """해당 날짜의 기사를 조회한다."""
        conn = self._get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT a.id, a.title, a.url, c.code AS category,
                       a.write_date, a.content
                FROM mynews_article a
                LEFT JOIN mynews_category c ON a.category_id = c.id
                WHERE a.write_date::date = %s AND a.deleted_at IS NULL
                """,
                (report_date,),
            )
            columns = ["id", "title", "url", "category", "write_date", "content"]
            rows = cursor.fetchall()
            cursor.close()
            return [dict(zip(columns, row)) for row in rows]
        finally:
            conn.close()

    def validate_articles(
        self, articles: List[Dict], suite: Optional[Dict] = None
    ) -> ValidationResult:
        """기사 목록에 Expectation Suite를 적용한다.

        Great Expectations 라이브러리 없이도 동작하는 간단한 규칙 기반 검증.
        """
        suite = suite or NEWS_ARTICLE_SUITE
        result = ValidationResult(suite["expectation_suite_name"])

        if not articles:
            logger.warning("검증할 기사가 없습니다")
            return result

        for expectation in suite["expectations"]:
            exp_type = expectation["expectation_type"]
            kwargs = expectation.get("kwargs", {})
            result.total_expectations += 1

            passed, detail = self._evaluate_expectation(articles, exp_type, kwargs)
            if passed:
                result.passed += 1
            else:
                result.failed += 1
            result.details.append(detail)

        logger.info(
            "품질 검증 완료: %s — %d/%d 통과 (점수: %.2f%%)",
            result.suite_name,
            result.passed,
            result.total_expectations,
            result.score * 100,
        )
        return result

    def _evaluate_expectation(
        self, articles: List[Dict], exp_type: str, kwargs: Dict
    ) -> tuple:
        """개별 Expectation을 평가한다."""
        column = kwargs.get("column", "")
        mostly = kwargs.get("mostly", 1.0)
        total = len(articles)

        if exp_type == "expect_column_to_exist":
            exists = any(column in a for a in articles)
            return exists, {"type": exp_type, "column": column, "passed": exists}

        elif exp_type == "expect_column_values_to_not_be_null":
            non_null = sum(1 for a in articles if a.get(column) is not None and a.get(column) != "")
            ratio = non_null / total if total > 0 else 0
            passed = ratio >= mostly
            return passed, {"type": exp_type, "column": column, "ratio": round(ratio, 4), "passed": passed}

        elif exp_type == "expect_column_value_lengths_to_be_between":
            min_val = kwargs.get("min_value", 0)
            max_val = kwargs.get("max_value", float("inf"))
            valid = sum(1 for a in articles if min_val <= len(str(a.get(column, ""))) <= max_val)
            ratio = valid / total if total > 0 else 0
            passed = ratio >= mostly
            return passed, {"type": exp_type, "column": column, "ratio": round(ratio, 4), "passed": passed}

        elif exp_type == "expect_column_values_to_match_regex":
            regex = kwargs.get("regex", "")
            pattern = re.compile(regex)
            valid = sum(1 for a in articles if pattern.match(str(a.get(column, ""))))
            ratio = valid / total if total > 0 else 0
            passed = ratio >= mostly
            return passed, {"type": exp_type, "column": column, "ratio": round(ratio, 4), "passed": passed}

        elif exp_type == "expect_column_values_to_be_in_set":
            value_set = set(kwargs.get("value_set", []))
            valid = sum(1 for a in articles if a.get(column) in value_set)
            ratio = valid / total if total > 0 else 0
            passed = ratio >= mostly
            return passed, {"type": exp_type, "column": column, "ratio": round(ratio, 4), "passed": passed}

        elif exp_type == "expect_column_values_to_be_unique":
            values = [a.get(column) for a in articles if a.get(column)]
            unique_count = len(set(values))
            total_count = len(values)
            ratio = unique_count / total_count if total_count > 0 else 1.0
            passed = ratio >= mostly
            return passed, {"type": exp_type, "column": column, "ratio": round(ratio, 4), "passed": passed}

        elif exp_type == "expect_table_row_count_to_be_between":
            min_val = kwargs.get("min_value", 0)
            max_val = kwargs.get("max_value", float("inf"))
            passed = min_val <= total <= max_val
            return passed, {"type": exp_type, "count": total, "passed": passed}

        # 알 수 없는 Expectation 타입
        logger.warning("지원하지 않는 expectation: %s", exp_type)
        return True, {"type": exp_type, "passed": True, "note": "미지원 — 건너뜀"}

    def run(self, report_date: str) -> ValidationResult:
        """전체 품질 검증 파이프라인을 실행한다."""
        logger.info("데이터 품질 검증 시작: %s", report_date)
        articles = self.fetch_articles(report_date)
        return self.validate_articles(articles)
