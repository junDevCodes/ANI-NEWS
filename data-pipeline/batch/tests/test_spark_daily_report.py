"""Spark 일간 리포트 단위 테스트"""

import json
import sys
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import MagicMock, patch

_root = str(Path(__file__).resolve().parent.parent.parent)
if _root not in sys.path:
    sys.path.insert(0, _root)

from batch.spark_daily_report import DailyReport, DailyReportGenerator


class _FakeExpr:
    def alias(self, *_args, **_kwargs):
        return self


class _FakeGrouped:
    def __init__(self, rows):
        self._rows = rows

    def agg(self, *_args, **_kwargs):
        return self

    def orderBy(self, *_args, **_kwargs):
        return self

    def limit(self, *_args, **_kwargs):
        return self

    def collect(self):
        return self._rows


class _FakeKeywordFrame:
    def __init__(self, rows):
        self._rows = rows

    def groupBy(self, *_args, **_kwargs):
        return _FakeGrouped(self._rows)


class _FakeSparkDataFrame:
    columns = ["category", "keywords"]
    dtypes = [("keywords", "array<string>")]

    def groupBy(self, *_args, **_kwargs):
        return _FakeGrouped(
            [
                {"category": "IT", "cnt": 2},
                {"category": "economy", "cnt": 1},
            ]
        )

    def select(self, *_args, **_kwargs):
        return _FakeKeywordFrame([{"keyword": "AI", "cnt": 2}])


class _FakeSpark:
    def createDataFrame(self, _articles):
        return _FakeSparkDataFrame()


# ============================================================
# DailyReport 모델 테스트
# ============================================================


class DailyReportTest(unittest.TestCase):
    """DailyReport 데이터 모델 테스트"""

    def test_초기_상태(self):
        """초기 리포트는 전체 기사 0건이다"""
        report = DailyReport("2026-02-05")
        self.assertEqual(report.total_articles, 0)
        self.assertEqual(report.analysis_engine, "python")
        self.assertEqual(report.category_counts, {})
        self.assertEqual(report.top_keywords, [])

    def test_to_dict(self):
        """딕셔너리 변환이 정상 동작한다"""
        report = DailyReport("2026-02-05")
        report.total_articles = 100
        report.analysis_engine = "spark"
        report.category_counts = {"economy": 50, "IT_science": 30}
        report.top_keywords = [("AI", 10), ("반도체", 7)]

        result = report.to_dict()

        self.assertEqual(result["report_date"], "2026-02-05")
        self.assertEqual(result["total_articles"], 100)
        self.assertEqual(result["analysis_engine"], "spark")
        self.assertEqual(len(result["top_keywords"]), 2)
        self.assertEqual(result["top_keywords"][0]["keyword"], "AI")

    def test_to_json(self):
        """JSON 직렬화가 정상 동작한다"""
        report = DailyReport("2026-02-05")
        report.total_articles = 5

        json_str = report.to_json()
        parsed = json.loads(json_str)

        self.assertEqual(parsed["report_date"], "2026-02-05")
        self.assertEqual(parsed["total_articles"], 5)


# ============================================================
# DailyReportGenerator.analyze 테스트
# ============================================================


class AnalyzeTest(unittest.TestCase):
    """기사 분석 테스트"""

    def setUp(self):
        self.generator = DailyReportGenerator()

    def test_빈_기사_리스트(self):
        """기사가 없으면 빈 리포트를 반환한다"""
        report = self.generator.analyze([], "2026-02-05")
        self.assertEqual(report.total_articles, 0)
        self.assertEqual(report.category_counts, {})

    def test_카테고리_집계(self):
        """카테고리별 기사 수를 정확히 집계한다"""
        articles = [
            {"category": "economy", "title": "경제 뉴스1"},
            {"category": "economy", "title": "경제 뉴스2"},
            {"category": "IT_science", "title": "IT 뉴스"},
        ]
        report = self.generator.analyze(articles, "2026-02-05")

        self.assertEqual(report.total_articles, 3)
        self.assertEqual(report.category_counts["economy"], 2)
        self.assertEqual(report.category_counts["IT_science"], 1)

    def test_미분류_카테고리_처리(self):
        """카테고리가 없는 기사는 '미분류'로 집계한다"""
        articles = [{"title": "카테고리 없음"}]
        report = self.generator.analyze(articles, "2026-02-05")
        self.assertIn("미분류", report.category_counts)

    def test_키워드_빈도_분석(self):
        """키워드 빈도를 정확히 분석한다"""
        articles = [
            {"category": "IT", "keywords": ["AI", "반도체"]},
            {"category": "IT", "keywords": ["AI", "양자컴퓨터"]},
            {"category": "IT", "keywords": ["AI"]},
        ]
        report = self.generator.analyze(articles, "2026-02-05")

        # AI가 3번으로 1위
        self.assertEqual(report.top_keywords[0], ("AI", 3))
        self.assertLessEqual(len(report.top_keywords), DailyReportGenerator.TOP_KEYWORD_COUNT)

    def test_키워드_문자열_파싱(self):
        """키워드가 JSON 문자열이면 파싱한다"""
        articles = [
            {"category": "IT", "keywords": '["AI", "로봇"]'},
        ]
        report = self.generator.analyze(articles, "2026-02-05")
        self.assertTrue(len(report.top_keywords) > 0)

    def test_키워드_쉼표_구분_문자열(self):
        """키워드가 쉼표 구분 문자열이면 분리한다"""
        articles = [
            {"category": "IT", "keywords": "AI, 반도체, 로봇"},
        ]
        report = self.generator.analyze(articles, "2026-02-05")
        self.assertEqual(len(report.top_keywords), 3)

    def test_시간대별_분포(self):
        """시간대별 기사 수를 정확히 집계한다"""
        articles = [
            {"category": "IT", "write_date": "2026-02-05T09:00:00"},
            {"category": "IT", "write_date": "2026-02-05T09:30:00"},
            {"category": "IT", "write_date": "2026-02-05T14:00:00"},
        ]
        report = self.generator.analyze(articles, "2026-02-05")

        self.assertEqual(report.hourly_distribution[9], 2)
        self.assertEqual(report.hourly_distribution[14], 1)

    def test_출처별_집계(self):
        """출처별 기사 수를 집계한다"""
        articles = [
            {"category": "IT", "source_name": "한겨레"},
            {"category": "IT", "source_name": "한겨레"},
            {"category": "IT", "source_name": "조선일보"},
        ]
        report = self.generator.analyze(articles, "2026-02-05")

        self.assertEqual(report.source_counts["한겨레"], 2)
        self.assertEqual(report.source_counts["조선일보"], 1)

    def test_출처_없는_기사(self):
        """출처가 없으면 '미상'으로 집계한다"""
        articles = [{"category": "IT"}]
        report = self.generator.analyze(articles, "2026-02-05")
        self.assertIn("미상", report.source_counts)

    def test_출처_없는_기사는_링크_도메인_보정(self):
        """source_name이 없으면 link 도메인을 출처로 사용한다"""
        articles = [
            {"category": "IT", "link": "https://www.example.com/a"},
            {"category": "IT", "link": "https://example.com/b"},
        ]
        report = self.generator.analyze(articles, "2026-02-05")
        self.assertEqual(report.source_counts["example.com"], 2)

    @patch("batch.spark_daily_report.count", return_value=_FakeExpr(), create=True)
    @patch("batch.spark_daily_report.desc", return_value=_FakeExpr(), create=True)
    @patch("batch.spark_daily_report.explode", return_value=_FakeExpr(), create=True)
    @patch("batch.spark_daily_report.col", return_value=_FakeExpr(), create=True)
    def test_spark_경로도_시간대_출처_집계한다(self, *_mocks):
        """Spark 분석 경로에서도 시간대/출처 집계가 채워진다"""
        self.generator._get_spark = MagicMock(return_value=_FakeSpark())
        articles = [
            {
                "category": "IT",
                "keywords": ["AI"],
                "write_date": "2026-02-05T09:00:00",
                "link": "https://www.example.com/a",
            },
            {
                "category": "economy",
                "keywords": ["AI"],
                "write_date": "2026-02-05T09:30:00",
                "link": "https://example.com/b",
            },
        ]

        report = self.generator.analyze_with_spark(articles, "2026-02-05")

        self.assertEqual(report.hourly_distribution[9], 2)
        self.assertEqual(report.source_counts["example.com"], 2)
        self.assertEqual(report.top_keywords[0], ("AI", 2))


# ============================================================
# run 통합 테스트
# ============================================================


class RunTest(unittest.TestCase):
    """배치 실행 통합 테스트"""

    def setUp(self):
        self.generator = DailyReportGenerator(output_dir="/tmp/test_reports")

    def test_dry_run_저장_안함(self):
        """dry_run=True이면 파일을 저장하지 않는다"""
        self.generator.collect_from_hdfs = MagicMock(return_value=[
            {"category": "IT", "title": "테스트", "keywords": ["AI"]},
        ])

        report = self.generator.run(
            report_date="2026-02-05",
            dry_run=True,
        )

        self.assertEqual(report.total_articles, 1)
        self.assertEqual(report.analysis_engine, "python")

    def test_DB_모드(self):
        """use_db=True면 collect_from_db를 사용한다"""
        self.generator.collect_from_db = MagicMock(return_value=[
            {"category": "economy", "title": "경제 뉴스"},
        ])

        report = self.generator.run(
            report_date="2026-02-05",
            use_db=True,
            dry_run=True,
        )

        self.generator.collect_from_db.assert_called_once_with("2026-02-05")
        self.assertEqual(report.total_articles, 1)

    def test_기본_날짜는_어제(self):
        """report_date 미지정 시 어제 날짜를 사용한다"""
        self.generator.collect_from_hdfs = MagicMock(return_value=[])

        report = self.generator.run(dry_run=True)

        # collect_from_hdfs 호출 시 어제 날짜 전달 확인
        call_args = self.generator.collect_from_hdfs.call_args[0]
        yesterday = (datetime.now().date() - __import__("datetime").timedelta(days=1))
        self.assertEqual(call_args[0], yesterday.strftime("%Y-%m-%d"))

    def test_빈_데이터_처리(self):
        """데이터가 없어도 에러 없이 빈 리포트를 반환한다"""
        self.generator.collect_from_hdfs = MagicMock(return_value=[])

        report = self.generator.run(
            report_date="2026-02-05",
            dry_run=True,
        )

        self.assertEqual(report.total_articles, 0)

    def test_use_spark_미설치시_python_폴백(self):
        """use_spark=True여도 Spark 미설치면 Python 분석으로 폴백한다"""
        self.generator.collect_from_hdfs = MagicMock(return_value=[{"category": "IT"}])

        with patch("batch.spark_daily_report.SparkSession", None):
            report = self.generator.run(
                report_date="2026-02-05",
                use_spark=True,
                dry_run=True,
            )

        self.assertEqual(report.analysis_engine, "python")

    def test_use_spark_실패시_python_폴백(self):
        """Spark 분석 실패 시 Python 분석으로 폴백한다"""
        self.generator.collect_from_hdfs = MagicMock(return_value=[{"category": "IT"}])
        self.generator.analyze_with_spark = MagicMock(side_effect=RuntimeError("boom"))
        self.generator.analyze = MagicMock(return_value=DailyReport("2026-02-05"))

        with patch("batch.spark_daily_report.SparkSession", object()):
            report = self.generator.run(
                report_date="2026-02-05",
                use_spark=True,
                dry_run=True,
            )

        self.generator.analyze.assert_called_once()
        self.assertEqual(report.analysis_engine, "python")


# ============================================================
# generate_chart 테스트
# ============================================================


class GenerateChartTest(unittest.TestCase):
    """차트 생성 테스트"""

    def setUp(self):
        self.generator = DailyReportGenerator()

    def test_키워드_없으면_생략(self):
        """키워드 데이터가 없으면 차트를 생성하지 않는다"""
        report = DailyReport("2026-02-05")
        result = self.generator.generate_chart(report, "/tmp/test.pdf")
        self.assertFalse(result)

    @patch("batch.spark_daily_report.plt", None)
    def test_matplotlib_없으면_생략(self):
        """matplotlib 미설치 시 False를 반환한다"""
        report = DailyReport("2026-02-05")
        report.top_keywords = [("AI", 10)]
        result = self.generator.generate_chart(report, "/tmp/test.pdf")
        self.assertFalse(result)


if __name__ == "__main__":
    unittest.main()
