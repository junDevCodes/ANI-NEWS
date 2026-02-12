"""Spark 일일 리포트 테스트."""

import json
import os
import sys
import types
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import MagicMock, patch

_root = str(Path(__file__).resolve().parent.parent.parent)
if _root not in sys.path:
    sys.path.insert(0, _root)

from batch.spark_daily_report import DailyReport, DailyReportGenerator


class _FakeGrouped:
    def __init__(self, rows):
        self._rows = rows

    def agg(self, *_args, **_kwargs):
        return self

    def orderBy(self, *_args, **_kwargs):
        return self

    def collect(self):
        return self._rows


class _FakeSparkDataFrame:
    def groupBy(self, *_args, **_kwargs):
        return _FakeGrouped(
            [
                {"category": "economy", "cnt": 2},
                {"category": "IT_science", "cnt": 1},
            ]
        )


class _FakeSpark:
    def createDataFrame(self, _articles):
        return _FakeSparkDataFrame()


class _FakeHdfsReader:
    def __init__(self, payload: str):
        self._payload = payload

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def read(self):
        return self._payload


class _FakeHdfsClient:
    def __init__(self, files, payloads):
        self._files = files
        self._payloads = payloads

    def list(self, _path):
        return self._files

    def read(self, path, encoding="utf-8"):  # pylint: disable=unused-argument
        return _FakeHdfsReader(self._payloads[path])


class DailyReportTest(unittest.TestCase):
    """DailyReport 모델 테스트."""

    def test_초기값(self):
        report = DailyReport("2025-10-10")
        self.assertEqual(report.total_articles, 0)
        self.assertEqual(report.analysis_engine, "python")
        self.assertEqual(report.top_keywords, [])
        self.assertEqual(report.trend_keywords, [])

    def test_to_dict_구조(self):
        report = DailyReport("2025-10-10")
        report.total_articles = 100
        report.analysis_engine = "spark"
        report.top_keywords = [("AI", 10)]
        report.trend_keywords = [("AI", 7)]

        result = report.to_dict()
        self.assertEqual(result["report_date"], "2025-10-10")
        self.assertEqual(result["analysis_engine"], "spark")
        self.assertEqual(result["top_keywords"][0]["keyword"], "AI")
        self.assertEqual(result["trend_keywords"][0]["count"], 7)

    def test_to_json_직렬화(self):
        report = DailyReport("2025-10-10")
        report.total_articles = 5
        parsed = json.loads(report.to_json())
        self.assertEqual(parsed["report_date"], "2025-10-10")
        self.assertEqual(parsed["total_articles"], 5)


class AnalyzeTest(unittest.TestCase):
    """Python 분석 경로 테스트."""

    def setUp(self):
        self.generator = DailyReportGenerator()

    def test_환경변수로_토크나이저_모드를_설정한다(self):
        with patch.dict(os.environ, {"REPORT_KEYWORD_TOKENIZER": "rule", "REPORT_KEYWORD_MIN_LEN": "3"}):
            generator = DailyReportGenerator()
        self.assertEqual(generator._keyword_tokenizer_mode, "rule")
        self.assertEqual(generator._keyword_min_len, 3)

    def test_빈_기사(self):
        report = self.generator.analyze([], "2025-10-10")
        self.assertEqual(report.total_articles, 0)
        self.assertEqual(report.category_counts, {})

    def test_카테고리_집계(self):
        articles = [
            {"category": "economy", "title": "AI 정책 발표"},
            {"category": "economy", "title": "코스피 반등"},
            {"category": "IT_science", "title": "AI 반도체 경쟁"},
        ]
        report = self.generator.analyze(articles, "2025-10-10")
        self.assertEqual(report.category_counts["economy"], 2)
        self.assertEqual(report.category_counts["IT_science"], 1)

    def test_키워드_로직_적용(self):
        articles = [
            {"category": "economy", "title": "AI 코스피 급등"},
            {"category": "economy", "title": "인공지능 정책 발표 코스피 상승"},
            {"category": "society", "title": "속보 뉴스 정치"},
        ]
        # 토크나이저 환경 의존성을 제거하기 위해 규칙 기반 모드로 고정한다.
        self.generator._keyword_tokenizer_mode = "rule"
        # 테스트 의도를 명시적으로 유지한다.
        self.generator._keyword_min_df = 2
        self.generator._collect_baseline_articles = MagicMock(return_value=[])
        report = self.generator.analyze(articles, "2025-10-10")
        top_tokens = [keyword for keyword, _count in report.top_keywords]
        self.assertIn("AI", top_tokens)
        self.assertIn("코스피", top_tokens)
        self.assertNotIn("뉴스", top_tokens)
        self.assertEqual(report.top_keywords, report.trend_keywords)

    @patch("batch.spark_daily_report.extract_top_keywords")
    def test_토크나이저_옵션을_키워드_추출기에_전달한다(self, mock_extract_top_keywords):
        mock_extract_top_keywords.return_value = [("AI", 1)]
        generator = DailyReportGenerator()
        generator._keyword_tokenizer_mode = "konlpy"
        generator._keyword_min_len = 3

        result = generator._compute_top_keywords([{"title": "인공지능 분석"}])

        self.assertEqual(result, [("AI", 1)])
        kwargs = mock_extract_top_keywords.call_args.kwargs
        self.assertEqual(kwargs["tokenizer_mode"], "konlpy")
        self.assertEqual(kwargs["min_token_len"], 3)

    def test_베이스라인이_있으면_추세_키워드가_분리된다(self):
        self.generator._keyword_min_df = 1
        self.generator._collect_baseline_articles = MagicMock(
            return_value=[
                {"title": "코스피 상승"},
                {"title": "코스피 보합"},
                {"title": "코스피 강세"},
                {"title": "코스피 하락"},
                {"title": "코스피 하락"},
                {"title": "코스피 투자"},
                {"title": "코스피 거래"},
            ]
        )
        articles = [
            {"category": "economy", "title": "마차도 노벨평화상"},
            {"category": "economy", "title": "마차도 휴전"},
            {"category": "economy", "title": "코스피 반등"},
        ]

        report = self.generator.analyze(articles, "2025-10-10")
        top_tokens = [keyword for keyword, _count in report.top_keywords]
        trend_tokens = [keyword for keyword, _count in report.trend_keywords]

        self.assertIn("코스피", top_tokens)
        self.assertNotIn("코스피", trend_tokens)
        self.assertIn("마차도", trend_tokens)

    def test_베이스라인_조회_실패시_상위_키워드로_fallback한다(self):
        self.generator._keyword_min_df = 1
        self.generator._collect_baseline_articles = MagicMock(side_effect=RuntimeError("db fail"))
        articles = [
            {"category": "economy", "title": "AI 코스피 급등"},
            {"category": "economy", "title": "인공지능 정책 발표 코스피 상승"},
        ]

        report = self.generator.analyze(articles, "2025-10-10")
        self.assertEqual(report.top_keywords, report.trend_keywords)

    def test_출처_도메인_보정(self):
        articles = [
            {"category": "economy", "title": "기사1", "link": "https://www.example.com/a"},
            {"category": "economy", "title": "기사2", "link": "https://example.com/b"},
        ]
        report = self.generator.analyze(articles, "2025-10-10")
        self.assertEqual(report.source_counts["example.com"], 2)

    def test_시간대_분포(self):
        articles = [
            {"category": "economy", "title": "기사1", "write_date": "2025-10-10T09:00:00"},
            {"category": "economy", "title": "기사2", "write_date": "2025-10-10T09:30:00"},
            {"category": "economy", "title": "기사3", "write_date": "2025-10-10T14:00:00"},
        ]
        report = self.generator.analyze(articles, "2025-10-10")
        self.assertEqual(report.hourly_distribution[9], 2)
        self.assertEqual(report.hourly_distribution[14], 1)


class CollectFromHdfsTest(unittest.TestCase):
    """HDFS 수집 경로 테스트."""

    def setUp(self):
        self.generator = DailyReportGenerator(
            hdfs_url="http://fake-hdfs:9870",
            hdfs_user="hdfs",
            hdfs_base_path="/user/news/realtime/",
        )

    def test_hdfs_단일_json_객체_수집(self):
        files = ["20251010_single.json"]
        path = "/user/news/realtime/20251010_single.json"
        payloads = {
            path: json.dumps({"title": "단일 기사", "category": "economy"}, ensure_ascii=False),
        }
        fake_client = _FakeHdfsClient(files, payloads)
        fake_module = types.SimpleNamespace(InsecureClient=lambda *_args, **_kwargs: fake_client)

        with patch.dict(sys.modules, {"hdfs": fake_module}):
            articles = self.generator.collect_from_hdfs("2025-10-10")

        self.assertEqual(len(articles), 1)
        self.assertEqual(articles[0]["title"], "단일 기사")

    def test_hdfs_json_배열_수집시_평탄화한다(self):
        files = ["20251010_array.json"]
        path = "/user/news/realtime/20251010_array.json"
        payloads = {
            path: json.dumps(
                [
                    {"title": "배열 기사1", "category": "economy"},
                    {"title": "배열 기사2", "category": "society"},
                ],
                ensure_ascii=False,
            ),
        }
        fake_client = _FakeHdfsClient(files, payloads)
        fake_module = types.SimpleNamespace(InsecureClient=lambda *_args, **_kwargs: fake_client)

        with patch.dict(sys.modules, {"hdfs": fake_module}):
            articles = self.generator.collect_from_hdfs("2025-10-10")

        self.assertEqual(len(articles), 2)
        self.assertEqual(articles[0]["title"], "배열 기사1")
        self.assertEqual(articles[1]["title"], "배열 기사2")

    def test_hdfs_비정상_payload는_건너뛴다(self):
        files = ["20251010_mixed.json"]
        path = "/user/news/realtime/20251010_mixed.json"
        payloads = {
            path: json.dumps(
                [
                    {"title": "정상 기사", "category": "economy"},
                    "문자열",
                    1,
                ],
                ensure_ascii=False,
            ),
        }
        fake_client = _FakeHdfsClient(files, payloads)
        fake_module = types.SimpleNamespace(InsecureClient=lambda *_args, **_kwargs: fake_client)

        with patch.dict(sys.modules, {"hdfs": fake_module}):
            articles = self.generator.collect_from_hdfs("2025-10-10")

        self.assertEqual(len(articles), 1)
        self.assertEqual(articles[0]["title"], "정상 기사")


class AnalyzeWithSparkTest(unittest.TestCase):
    """Spark 분석 경로 테스트."""

    @patch("batch.spark_daily_report.count", create=True)
    @patch("batch.spark_daily_report.desc", create=True)
    @patch("batch.spark_daily_report.col", create=True)
    def test_spark_경로_카테고리_집계(self, *_mocks):
        generator = DailyReportGenerator()
        generator._get_spark = MagicMock(return_value=_FakeSpark())
        articles = [
            {"category": "economy", "title": "AI 코스피 반등"},
            {"category": "economy", "title": "코스피 신고가"},
            {"category": "IT_science", "title": "AI 반도체"},
        ]
        report = generator.analyze_with_spark(articles, "2025-10-10")
        self.assertEqual(report.category_counts["economy"], 2)
        self.assertEqual(report.category_counts["IT_science"], 1)
        self.assertTrue(len(report.top_keywords) > 0)


class PeriodRollupTest(unittest.TestCase):
    """기간 롤업 집계 테스트."""

    def test_주간_롤업은_일간_스냅샷_합산으로_계산한다(self):
        generator = DailyReportGenerator()
        generator._collect_daily_snapshots = MagicMock(
            return_value=[
                {
                    "report_date": "2025-10-09",
                    "payload": {
                        "total_articles": 10,
                        "category_counts": {"economy": 7, "society": 3},
                        "hourly_distribution": {"9": 4},
                        "source_counts": {"A": 10},
                        "top_keywords": [{"keyword": "AI", "count": 4}],
                        "trend_keywords": [{"keyword": "코스피", "count": 3}],
                    },
                },
                {
                    "report_date": "2025-10-10",
                    "payload": {
                        "total_articles": 5,
                        "category_counts": {"economy": 2, "IT_science": 3},
                        "hourly_distribution": {"9": 1, "10": 2},
                        "source_counts": {"A": 1, "B": 4},
                        "top_keywords": [{"keyword": "AI", "count": 1}],
                        "trend_keywords": [{"keyword": "마차도", "count": 2}],
                    },
                },
            ]
        )

        report = generator._rollup_daily_snapshots("week", "2025-10-10")

        self.assertEqual(report.period_type, "week")
        self.assertEqual(report.total_articles, 15)
        self.assertEqual(report.category_counts["economy"], 9)
        self.assertEqual(report.hourly_distribution[9], 5)
        self.assertEqual(report.source_counts["A"], 11)
        top_tokens = [keyword for keyword, _count in report.top_keywords]
        self.assertIn("AI", top_tokens)


class RunTest(unittest.TestCase):
    """run 메서드 통합 테스트."""

    def setUp(self):
        self.generator = DailyReportGenerator(output_dir="/tmp/test_reports")

    def test_dry_run이면_저장하지_않는다(self):
        self.generator.collect_from_hdfs = MagicMock(return_value=[{"category": "economy", "title": "AI"}])
        self.generator.save_to_db = MagicMock()
        self.generator.export_json_file = MagicMock()

        report = self.generator.run(report_date="2025-10-10", dry_run=True)
        self.assertEqual(report.total_articles, 1)
        self.generator.save_to_db.assert_not_called()
        self.generator.export_json_file.assert_not_called()

    def test_기본_저장은_db이다(self):
        self.generator.collect_from_hdfs = MagicMock(return_value=[{"category": "economy", "title": "AI"}])
        self.generator.save_to_db = MagicMock()
        self.generator.export_json_file = MagicMock()

        self.generator.run(report_date="2025-10-10", dry_run=False)
        self.generator.save_to_db.assert_called_once()
        self.generator.export_json_file.assert_called_once()

    def test_output_dir가_없으면_파일_저장을_생략한다(self):
        generator = DailyReportGenerator(output_dir=None)
        generator.collect_from_hdfs = MagicMock(return_value=[{"category": "economy", "title": "AI"}])
        generator.save_to_db = MagicMock()
        generator.export_json_file = MagicMock()

        generator.run(report_date="2025-10-10", dry_run=False)
        generator.save_to_db.assert_called_once()
        generator.export_json_file.assert_not_called()

    def test_use_db_경로를_사용한다(self):
        self.generator.collect_from_db = MagicMock(return_value=[{"category": "economy", "title": "코스피"}])
        self.generator.save_to_db = MagicMock()
        self.generator.export_json_file = MagicMock()

        report = self.generator.run(report_date="2025-10-10", use_db=True, dry_run=False)
        self.generator.collect_from_db.assert_called_once_with("2025-10-10")
        self.assertEqual(report.total_articles, 1)

    def test_use_spark_실패시_python_fallback(self):
        self.generator.collect_from_hdfs = MagicMock(return_value=[{"category": "economy", "title": "AI"}])
        self.generator.analyze_with_spark = MagicMock(side_effect=RuntimeError("boom"))
        self.generator.analyze = MagicMock(return_value=DailyReport("2025-10-10"))
        self.generator.save_to_db = MagicMock()
        self.generator.export_json_file = MagicMock()

        with patch("batch.spark_daily_report.SparkSession", object()):
            report = self.generator.run(report_date="2025-10-10", use_spark=True, dry_run=False)

        self.generator.analyze.assert_called_once()
        self.assertEqual(report.analysis_engine, "python")

    def test_report_date_미지정이면_어제를_사용한다(self):
        self.generator.collect_from_hdfs = MagicMock(return_value=[])
        self.generator.save_to_db = MagicMock()
        self.generator.export_json_file = MagicMock()

        self.generator.run(dry_run=False)
        called_date = self.generator.collect_from_hdfs.call_args[0][0]
        expected = (datetime.now().date() - __import__("datetime").timedelta(days=1)).strftime("%Y-%m-%d")
        self.assertEqual(called_date, expected)

    def test_export_json_file(self):
        report = DailyReport("2025-10-10")
        report.total_articles = 3
        report.top_keywords = [("AI", 2)]

        with patch("batch.spark_daily_report.Path.mkdir") as _mkdir, patch(
            "batch.spark_daily_report.Path.write_text"
        ) as write_text:
            self.generator.export_json_file(report)
            write_text.assert_called_once()


if __name__ == "__main__":
    unittest.main()
