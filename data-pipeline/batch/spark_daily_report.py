"""Spark 일일 리포트 생성 배치."""

import argparse
import json
import os
import sys
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

_root = str(Path(__file__).resolve().parent.parent)
if _root not in sys.path:
    sys.path.insert(0, _root)

from batch.trending_keywords import extract_top_keywords, extract_trending_keywords
from common.logger import get_logger

logger = get_logger("spark_daily_report")

try:
    from pyspark.sql import SparkSession
    from pyspark.sql.functions import col, count, desc
except ImportError:  # pragma: no cover
    SparkSession = None  # type: ignore

try:
    import psycopg2
    from psycopg2.extras import Json
except ImportError:  # pragma: no cover
    psycopg2 = None  # type: ignore
    Json = None  # type: ignore


class DailyReport:
    """일일 리포트 데이터 모델."""

    def __init__(self, report_date: str):
        self.report_date = report_date
        self.period_type: str = "daily"
        self.period_start: str = report_date
        self.period_end: str = report_date
        self.total_articles: int = 0
        self.analysis_engine: str = "python"
        self.category_counts: Dict[str, int] = {}
        self.top_keywords: List[Tuple[str, int]] = []
        self.trend_keywords: List[Tuple[str, int]] = []
        self.hourly_distribution: Dict[int, int] = {}
        self.source_counts: Dict[str, int] = {}

    def to_dict(self) -> Dict[str, Any]:
        """리포트 객체를 dict로 변환한다."""
        top_keywords = [{"keyword": k, "count": c} for k, c in self.top_keywords]
        trend_keywords = [{"keyword": k, "count": c} for k, c in self.trend_keywords]
        payload = {
            "report_date": self.report_date,
            "period_type": self.period_type,
            "period_start": self.period_start,
            "period_end": self.period_end,
            "total_articles": self.total_articles,
            "analysis_engine": self.analysis_engine,
            "category_counts": self.category_counts,
            "top_keywords": top_keywords,
            "trend_keywords": trend_keywords,
            "hourly_distribution": self.hourly_distribution,
            "source_counts": self.source_counts,
        }
        if self.period_type == "daily":
            payload.pop("period_type", None)
            payload.pop("period_start", None)
            payload.pop("period_end", None)
        return payload

    def to_json(self) -> str:
        """리포트 객체를 JSON 문자열로 변환한다."""
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2)


class DailyReportGenerator:
    """일일 뉴스 리포트 생성기."""

    TOP_KEYWORD_COUNT = 10
    DEFAULT_MIN_DF = 2
    TREND_BASELINE_DAYS = 7
    PERIOD_DAILY = "daily"
    PERIOD_WEEK = "week"
    PERIOD_MONTH = "month"
    PERIOD_YEAR = "year"
    PERIOD_CHOICES = {PERIOD_DAILY, PERIOD_WEEK, PERIOD_MONTH, PERIOD_YEAR}

    def __init__(
        self,
        hdfs_url: str = "http://localhost:9870",
        hdfs_user: str = "hdfs",
        hdfs_base_path: str = "/user/news/realtime/",
        db_config: Optional[Dict[str, str]] = None,
        output_dir: Optional[str] = None,
    ):
        self._hdfs_url = hdfs_url
        self._hdfs_user = hdfs_user
        self._hdfs_base_path = hdfs_base_path.rstrip("/") + "/"
        self._db_config = db_config or {}
        self._output_dir = output_dir
        self._spark = None
        self._top_keyword_count = int(os.getenv("REPORT_KEYWORD_TOP_N", str(self.TOP_KEYWORD_COUNT)))
        self._keyword_min_df = int(os.getenv("REPORT_KEYWORD_MIN_DF", str(self.DEFAULT_MIN_DF)))
        self._keyword_tokenizer_mode = os.getenv("REPORT_KEYWORD_TOKENIZER", "auto").strip().lower() or "auto"
        self._keyword_min_len = int(os.getenv("REPORT_KEYWORD_MIN_LEN", "2"))

    def _get_spark(self) -> Any:
        """Spark 세션을 반환한다."""
        if self._spark is None:
            if SparkSession is None:
                raise RuntimeError("pyspark 패키지가 필요합니다.")
            self._spark = (
                SparkSession.builder.appName("ANI-DailyNewsReport")
                .master("local[*]")
                .config("spark.driver.host", "localhost")
                .config("spark.driver.bindAddress", "127.0.0.1")
                .config("spark.ui.enabled", "false")
                .getOrCreate()
            )
        return self._spark

    def _get_db_connection(self):
        """PostgreSQL 연결을 생성한다."""
        if psycopg2 is None:
            raise RuntimeError("psycopg2-binary 패키지가 필요합니다.")
        return psycopg2.connect(
            host=self._db_config.get("host", "localhost"),
            port=self._db_config.get("port", "5432"),
            database=self._db_config.get("name", "custom_news"),
            user=self._db_config.get("user", "ssafy"),
            password=self._db_config.get("password", "ssafy"),
        )

    def _iter_keywords(self, article: Dict[str, Any]) -> List[str]:
        """기사 데이터의 keywords 필드를 문자열 리스트로 정규화한다."""
        keywords = article.get("keywords", [])
        if isinstance(keywords, str):
            try:
                parsed = json.loads(keywords)
            except (json.JSONDecodeError, TypeError):
                parsed = [k.strip() for k in keywords.split(",") if k.strip()]
        elif isinstance(keywords, list):
            parsed = keywords
        else:
            parsed = []
        return [str(k).strip() for k in parsed if str(k).strip()]

    def _extract_domain(self, link: Any) -> str:
        """링크에서 도메인을 추출한다."""
        if not link:
            return ""
        try:
            hostname = (urlparse(str(link).strip()).hostname or "").strip().lower()
        except Exception:
            return ""
        if hostname.startswith("www."):
            return hostname[4:]
        return hostname

    def _resolve_source_name(self, article: Dict[str, Any]) -> str:
        """출처명을 우선순위(source_name > link domain > 미상)로 결정한다."""
        source_name = str(article.get("source_name") or "").strip()
        if source_name:
            return source_name
        domain = self._extract_domain(article.get("link"))
        if domain:
            return domain
        return "미상"

    def _build_hourly_distribution(self, articles: List[Dict[str, Any]]) -> Dict[int, int]:
        """시간대별 기사 분포를 계산한다."""
        counter: Counter[int] = Counter()
        for article in articles:
            write_date = article.get("write_date")
            if not write_date:
                continue
            try:
                if isinstance(write_date, str):
                    dt = datetime.fromisoformat(write_date.replace("Z", "+00:00"))
                else:
                    dt = write_date
                counter[int(dt.hour)] += 1
            except Exception:
                continue
        return dict(sorted(counter.items()))

    def _build_source_counts(self, articles: List[Dict[str, Any]]) -> Dict[str, int]:
        """출처별 기사 수를 계산한다."""
        counter: Counter[str] = Counter()
        for article in articles:
            counter[self._resolve_source_name(article)] += 1
        return dict(counter.most_common(10))

    def _compute_top_keywords(self, articles: List[Dict[str, Any]]) -> List[Tuple[str, int]]:
        """당일 상위 키워드를 계산한다."""
        keywords = extract_top_keywords(
            articles=articles,
            top_n=self._top_keyword_count,
            min_df=self._keyword_min_df,
            iter_keywords=self._iter_keywords,
            tokenizer_mode=self._keyword_tokenizer_mode,
            min_token_len=self._keyword_min_len,
        )
        if keywords:
            return keywords

        fallback_counter: Counter[str] = Counter()
        for article in articles:
            for keyword in self._iter_keywords(article):
                fallback_counter[keyword] += 1
        return fallback_counter.most_common(self._top_keyword_count)

    def _collect_baseline_articles(self, report_date: str) -> List[Dict[str, Any]]:
        """기준일 이전 N일(기본 7일)의 기사 목록을 조회한다."""
        base_date = datetime.strptime(report_date, "%Y-%m-%d").date()
        start_date = base_date - timedelta(days=self.TREND_BASELINE_DAYS)
        end_date = base_date - timedelta(days=1)
        if start_date > end_date:
            return []

        conn = self._get_db_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT
                        a.title,
                        a.content,
                        a.writer,
                        a.write_date,
                        a.url AS link,
                        c.code AS category,
                        s.name AS source_name
                    FROM mynews_article a
                    LEFT JOIN mynews_category c ON a.category_id = c.id
                    LEFT JOIN mynews_source s ON a.source_id = s.id
                    WHERE a.write_date::date BETWEEN %s AND %s
                      AND a.deleted_at IS NULL
                    ORDER BY a.write_date
                    """,
                    (start_date.strftime("%Y-%m-%d"), end_date.strftime("%Y-%m-%d")),
                )
                rows = cursor.fetchall()
            columns = [
                "title",
                "content",
                "writer",
                "write_date",
                "link",
                "category",
                "source_name",
            ]
            return [dict(zip(columns, row)) for row in rows]
        finally:
            conn.close()

    def _compute_trend_keywords(
        self,
        articles: List[Dict[str, Any]],
        report_date: str,
        top_keywords: List[Tuple[str, int]],
    ) -> List[Tuple[str, int]]:
        """기준일 이전 7일 대비 상승한 추세 키워드를 계산한다."""
        if not articles:
            return []
        try:
            baseline_articles = self._collect_baseline_articles(report_date)
        except Exception as exc:
            logger.warning("추세 키워드 baseline 조회 실패, top_keywords fallback 사용: %s", exc)
            return top_keywords

        if not baseline_articles:
            return top_keywords

        trend_keywords = extract_trending_keywords(
            articles=articles,
            baseline_articles=baseline_articles,
            top_n=self._top_keyword_count,
            min_df=self._keyword_min_df,
            baseline_days=self.TREND_BASELINE_DAYS,
            iter_keywords=self._iter_keywords,
            tokenizer_mode=self._keyword_tokenizer_mode,
            min_token_len=self._keyword_min_len,
        )
        if trend_keywords:
            return trend_keywords
        return top_keywords

    def _resolve_period_range(self, report_date: str, period: str) -> Tuple[date, date]:
        """기간 타입과 기준일로 캘린더 구간을 계산한다."""
        base_date = datetime.strptime(report_date, "%Y-%m-%d").date()
        if period == self.PERIOD_WEEK:
            start = base_date - timedelta(days=base_date.weekday())
            return start, start + timedelta(days=6)
        if period == self.PERIOD_MONTH:
            start = base_date.replace(day=1)
            if start.month == 12:
                next_month = start.replace(year=start.year + 1, month=1, day=1)
            else:
                next_month = start.replace(month=start.month + 1, day=1)
            return start, next_month - timedelta(days=1)
        if period == self.PERIOD_YEAR:
            start = base_date.replace(month=1, day=1)
            end = base_date.replace(month=12, day=31)
            return start, end
        return base_date, base_date

    def _collect_daily_snapshots(self, period_start: date, period_end: date) -> List[Dict[str, Any]]:
        """일간 스냅샷 테이블에서 기간 구간 데이터를 조회한다."""
        conn = self._get_db_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT report_date, payload
                    FROM mynews_daily_report_snapshot
                    WHERE report_date BETWEEN %s AND %s
                    ORDER BY report_date
                    """,
                    (period_start.strftime("%Y-%m-%d"), period_end.strftime("%Y-%m-%d")),
                )
                rows = cursor.fetchall()
        finally:
            conn.close()

        snapshots: List[Dict[str, Any]] = []
        for report_day, payload in rows:
            if isinstance(payload, dict):
                snapshots.append({"report_date": report_day, "payload": payload})
        return snapshots

    def _parse_count_map(self, value: Any) -> Dict[str, int]:
        """집계 dict 값을 안전하게 정수 맵으로 변환한다."""
        if not isinstance(value, dict):
            return {}
        parsed: Dict[str, int] = {}
        for key, raw_count in value.items():
            try:
                parsed[str(key)] = int(raw_count)
            except (TypeError, ValueError):
                continue
        return parsed

    def _parse_keyword_counts(self, value: Any) -> Counter[str]:
        """키워드 배열 값을 Counter로 변환한다."""
        counter: Counter[str] = Counter()
        if not isinstance(value, list):
            return counter
        for row in value:
            if not isinstance(row, dict):
                continue
            keyword = str(row.get("keyword") or "").strip()
            if not keyword:
                continue
            try:
                count_value = int(row.get("count", 0))
            except (TypeError, ValueError):
                continue
            if count_value > 0:
                counter[keyword] += count_value
        return counter

    def _rollup_daily_snapshots(self, period: str, report_date: str) -> DailyReport:
        """일간 스냅샷을 합산해 주/월/년 리포트를 생성한다."""
        period_start, period_end = self._resolve_period_range(report_date, period)
        snapshots = self._collect_daily_snapshots(period_start, period_end)

        report = DailyReport(report_date)
        report.period_type = period
        report.period_start = period_start.strftime("%Y-%m-%d")
        report.period_end = period_end.strftime("%Y-%m-%d")
        report.analysis_engine = "rollup"

        category_counter: Counter[str] = Counter()
        hour_counter: Counter[int] = Counter()
        source_counter: Counter[str] = Counter()
        top_keyword_counter: Counter[str] = Counter()
        trend_keyword_counter: Counter[str] = Counter()

        for snapshot in snapshots:
            payload = snapshot["payload"]
            try:
                report.total_articles += int(payload.get("total_articles", 0))
            except (TypeError, ValueError):
                continue

            category_counter.update(self._parse_count_map(payload.get("category_counts")))

            for hour_key, count_value in self._parse_count_map(payload.get("hourly_distribution")).items():
                try:
                    hour_counter[int(hour_key)] += int(count_value)
                except (TypeError, ValueError):
                    continue

            source_counter.update(self._parse_count_map(payload.get("source_counts")))
            top_keyword_counter.update(self._parse_keyword_counts(payload.get("top_keywords")))
            trend_keyword_counter.update(self._parse_keyword_counts(payload.get("trend_keywords")))

        report.category_counts = dict(category_counter.most_common())
        report.hourly_distribution = dict(sorted(hour_counter.items()))
        report.source_counts = dict(source_counter.most_common(10))
        report.top_keywords = top_keyword_counter.most_common(self._top_keyword_count)
        if trend_keyword_counter:
            report.trend_keywords = trend_keyword_counter.most_common(self._top_keyword_count)
        else:
            report.trend_keywords = report.top_keywords
        return report

    def collect_from_db(self, report_date: str) -> List[Dict[str, Any]]:
        """PostgreSQL에서 특정 날짜 기사 목록을 조회한다."""
        conn = self._get_db_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT
                        a.title,
                        a.content,
                        a.writer,
                        a.write_date,
                        a.url AS link,
                        c.code AS category,
                        s.name AS source_name
                    FROM mynews_article a
                    LEFT JOIN mynews_category c ON a.category_id = c.id
                    LEFT JOIN mynews_source s ON a.source_id = s.id
                    WHERE a.write_date::date = %s
                      AND a.deleted_at IS NULL
                    ORDER BY a.write_date
                    """,
                    (report_date,),
                )
                rows = cursor.fetchall()
            columns = [
                "title",
                "content",
                "writer",
                "write_date",
                "link",
                "category",
                "source_name",
            ]
            return [dict(zip(columns, row)) for row in rows]
        finally:
            conn.close()

    def collect_from_hdfs(self, report_date: str) -> List[Dict[str, Any]]:
        """HDFS에서 특정 날짜 기사 목록을 조회한다."""
        try:
            from hdfs import InsecureClient
        except ImportError:
            raise RuntimeError("hdfs 패키지가 필요합니다.")

        client = InsecureClient(self._hdfs_url, user=self._hdfs_user)
        date_prefix = report_date.replace("-", "")
        articles: List[Dict[str, Any]] = []

        try:
            files = client.list(self._hdfs_base_path)
        except Exception as exc:
            logger.warning("HDFS 경로 목록 조회 실패: %s", exc)
            return []

        for filename in files:
            if not filename.startswith(date_prefix):
                continue
            path = self._hdfs_base_path + filename
            try:
                with client.read(path, encoding="utf-8") as reader:
                    data = json.loads(reader.read())
                    if isinstance(data, list):
                        invalid_count = 0
                        for item in data:
                            if isinstance(item, dict):
                                articles.append(item)
                            else:
                                invalid_count += 1
                        if invalid_count:
                            logger.warning(
                                "HDFS 파일 구조 경고(%s): 배열 원소 %d건이 JSON 객체가 아닙니다.",
                                filename,
                                invalid_count,
                            )
                    elif isinstance(data, dict):
                        articles.append(data)
                    else:
                        logger.warning(
                            "HDFS 파일 구조 경고(%s): JSON 객체/배열이 아닙니다(%s).",
                            filename,
                            type(data).__name__,
                        )
            except Exception as exc:
                logger.warning("HDFS 파일 읽기 실패(%s): %s", filename, exc)

        return articles

    def analyze(self, articles: List[Dict[str, Any]], report_date: str) -> DailyReport:
        """Python 경로로 리포트를 생성한다."""
        report = DailyReport(report_date)
        report.total_articles = len(articles)
        if not articles:
            return report

        category_counter: Counter[str] = Counter()
        for article in articles:
            category = str(article.get("category") or "미분류").strip()
            category_counter[category] += 1
        report.category_counts = dict(category_counter.most_common())

        top_keywords = self._compute_top_keywords(articles)
        report.top_keywords = top_keywords
        report.trend_keywords = self._compute_trend_keywords(articles, report_date, top_keywords)

        report.hourly_distribution = self._build_hourly_distribution(articles)
        report.source_counts = self._build_source_counts(articles)
        return report

    def analyze_with_spark(self, articles: List[Dict[str, Any]], report_date: str) -> DailyReport:
        """Spark 경로로 리포트를 생성한다."""
        report = DailyReport(report_date)
        report.total_articles = len(articles)
        if not articles:
            return report

        spark = self._get_spark()
        df = spark.createDataFrame(articles)
        category_rows = (
            df.groupBy("category")
            .agg(count("*").alias("cnt"))
            .orderBy(desc("cnt"))
            .collect()
        )
        report.category_counts = {
            str(row["category"] or "미분류"): int(row["cnt"])
            for row in category_rows
        }

        top_keywords = self._compute_top_keywords(articles)
        report.top_keywords = top_keywords
        report.trend_keywords = self._compute_trend_keywords(articles, report_date, top_keywords)

        report.hourly_distribution = self._build_hourly_distribution(articles)
        report.source_counts = self._build_source_counts(articles)
        return report

    def save_to_db(self, report: DailyReport) -> None:
        """일일 리포트를 DB에 upsert한다."""
        if Json is None:
            raise RuntimeError("psycopg2-binary 패키지가 필요합니다.")

        conn = self._get_db_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO mynews_daily_report_snapshot
                    (report_date, payload, analysis_engine, total_articles, created_at, updated_at)
                    VALUES (%s, %s, %s, %s, NOW(), NOW())
                    ON CONFLICT (report_date)
                    DO UPDATE SET
                        payload = EXCLUDED.payload,
                        analysis_engine = EXCLUDED.analysis_engine,
                        total_articles = EXCLUDED.total_articles,
                        updated_at = NOW()
                    """,
                    (
                        report.report_date,
                        Json(report.to_dict()),
                        report.analysis_engine,
                        report.total_articles,
                    ),
                )
            conn.commit()
        finally:
            conn.close()

    def save_periodic_to_db(self, report: DailyReport) -> None:
        """기간 리포트를 DB에 upsert한다."""
        if Json is None:
            raise RuntimeError("psycopg2-binary 패키지가 필요합니다.")

        conn = self._get_db_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO mynews_period_report_snapshot
                    (period_type, period_start, period_end, payload, analysis_engine, total_articles, created_at, updated_at)
                    VALUES (%s, %s, %s, %s, %s, %s, NOW(), NOW())
                    ON CONFLICT (period_type, period_start, period_end)
                    DO UPDATE SET
                        payload = EXCLUDED.payload,
                        analysis_engine = EXCLUDED.analysis_engine,
                        total_articles = EXCLUDED.total_articles,
                        updated_at = NOW()
                    """,
                    (
                        report.period_type,
                        report.period_start,
                        report.period_end,
                        Json(report.to_dict()),
                        report.analysis_engine,
                        report.total_articles,
                    ),
                )
            conn.commit()
        finally:
            conn.close()

    def export_json_file(self, report: DailyReport) -> Path:
        """요청 시 리포트 JSON 파일을 추가로 저장한다."""
        output_dir = Path(self._output_dir or "")
        output_dir.mkdir(parents=True, exist_ok=True)
        if report.period_type == self.PERIOD_DAILY:
            filename = f"report_{report.report_date}.json"
        else:
            filename = (
                f"report_{report.period_type}_{report.period_start}_{report.period_end}.json"
            )
        json_path = output_dir / filename
        json_path.write_text(report.to_json(), encoding="utf-8")
        logger.info("JSON 리포트 파일 저장: %s", json_path)
        return json_path

    def run(
        self,
        report_date: Optional[str] = None,
        period: str = PERIOD_DAILY,
        use_db: bool = False,
        use_spark: bool = False,
        dry_run: bool = False,
    ) -> DailyReport:
        """일일 리포트 배치를 실행한다."""
        if not report_date:
            report_date = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")

        if period not in self.PERIOD_CHOICES:
            raise ValueError(f"지원하지 않는 period 값입니다: {period}")

        logger.info(
            "리포트 생성 시작 (기간: %s, 날짜: %s, DB모드: %s)",
            period,
            report_date,
            use_db,
        )

        if period != self.PERIOD_DAILY:
            report = self._rollup_daily_snapshots(period, report_date)
            logger.info("롤업 결과:")
            logger.info("  기간: %s (%s ~ %s)", report.period_type, report.period_start, report.period_end)
            logger.info("  전체 기사: %d건", report.total_articles)
            logger.info("  카테고리: %s", report.category_counts)
            logger.info("  상위 키워드: %s", report.top_keywords)
            logger.info("  추세 키워드: %s", report.trend_keywords)
            logger.info("  시간대 분포: %s", report.hourly_distribution)

            if dry_run:
                logger.info("[DRY-RUN] 저장 생략")
                return report

            self.save_periodic_to_db(report)
            logger.info(
                "기간 리포트 저장 완료: %s (%s ~ %s)",
                report.period_type,
                report.period_start,
                report.period_end,
            )
            if self._output_dir:
                self.export_json_file(report)
            return report

        logger.info("일간 리포트 생성 시작 (날짜: %s, DB모드: %s)", report_date, use_db)
        articles = self.collect_from_db(report_date) if use_db else self.collect_from_hdfs(report_date)
        logger.info("수집된 기사: %d건", len(articles))

        analysis_engine = "python"
        if use_spark:
            if SparkSession is None:
                logger.warning("Spark가 설치되지 않아 Python 분석으로 fallback합니다.")
                report = self.analyze(articles, report_date)
            else:
                try:
                    report = self.analyze_with_spark(articles, report_date)
                    analysis_engine = "spark"
                except Exception as exc:
                    logger.warning("Spark 분석 실패, Python fallback 사용: %s", exc)
                    report = self.analyze(articles, report_date)
        else:
            report = self.analyze(articles, report_date)

        report.analysis_engine = analysis_engine
        logger.info("분석 결과:")
        logger.info("  분석 엔진: %s", report.analysis_engine)
        logger.info("  전체 기사: %d건", report.total_articles)
        logger.info("  카테고리: %s", report.category_counts)
        logger.info("  상위 키워드: %s", report.top_keywords)
        logger.info("  추세 키워드: %s", report.trend_keywords)
        logger.info("  시간대 분포: %s", report.hourly_distribution)

        if dry_run:
            logger.info("[DRY-RUN] 저장 생략")
            return report

        self.save_to_db(report)
        logger.info("DB 리포트 저장 완료: %s", report.report_date)

        if self._output_dir:
            self.export_json_file(report)

        return report

    def close(self) -> None:
        """리소스를 정리한다."""
        if self._spark:
            self._spark.stop()
            self._spark = None


def main() -> None:
    """CLI 엔트리포인트."""
    import config

    parser = argparse.ArgumentParser(description="Spark 일일 뉴스 분석 리포트")
    parser.add_argument("--date", type=str, default=None, help="분석 날짜 (YYYY-MM-DD)")
    parser.add_argument(
        "--period",
        type=str,
        choices=["daily", "week", "month", "year"],
        default="daily",
        help="리포트 기간 타입",
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default="",
        help="선택 출력 디렉토리(지정 시 JSON 파일도 저장)",
    )
    parser.add_argument("--use-db", action="store_true", help="PostgreSQL에서 기사 조회")
    parser.add_argument("--use-spark", action="store_true", help="Spark 분석 경로 사용")
    parser.add_argument("--dry-run", action="store_true", help="저장 없이 로그만 출력")
    args = parser.parse_args()

    db_config = {
        "host": config.DB_HOST,
        "port": config.DB_PORT,
        "name": config.DB_NAME,
        "user": config.DB_USERNAME,
        "password": config.DB_PASSWORD,
    }

    generator = DailyReportGenerator(
        hdfs_url=config.HDFS_URL,
        hdfs_user=config.HDFS_USER,
        db_config=db_config,
        output_dir=args.output_dir or None,
    )
    try:
        generator.run(
            report_date=args.date,
            period=args.period,
            use_db=args.use_db,
            use_spark=args.use_spark,
            dry_run=args.dry_run,
        )
    finally:
        generator.close()


if __name__ == "__main__":
    main()
