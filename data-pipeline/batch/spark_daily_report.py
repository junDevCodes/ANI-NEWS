"""Spark 일간 뉴스 분석 리포트 생성

HDFS 또는 PostgreSQL에서 뉴스 데이터를 로드하여 일간 분석 리포트를 생성한다.
카테고리별 기사 수, 인기 키워드 Top 10, 시간대별 기사 분포를 분석한다.

사용법 (단독 실행):
    python -m batch.spark_daily_report                        # 어제 데이터 분석
    python -m batch.spark_daily_report --date 2026-02-05      # 특정 날짜 분석
    python -m batch.spark_daily_report --output-dir ./reports  # 출력 경로 지정
    python -m batch.spark_daily_report --use-db                # DB 기반 분석
    python -m batch.spark_daily_report --dry-run               # 저장 없이 출력만
"""

import argparse
import json
import os
import sys
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

_root = str(Path(__file__).resolve().parent.parent)
if _root not in sys.path:
    sys.path.insert(0, _root)

from common.logger import get_logger

logger = get_logger("spark_daily_report")

try:
    from pyspark.sql import SparkSession
    from pyspark.sql.functions import col, count, desc, explode, from_json
    from pyspark.sql.types import ArrayType, StringType
except ImportError:
    SparkSession = None  # type: ignore

try:
    import matplotlib
    matplotlib.use("Agg")  # 비대화형 백엔드
    import matplotlib.pyplot as plt
except ImportError:
    plt = None  # type: ignore

try:
    import psycopg2
except ImportError:
    psycopg2 = None  # type: ignore


# ============================================================
# 리포트 데이터 모델
# ============================================================


class DailyReport:
    """일간 리포트 데이터 모델."""

    def __init__(self, report_date: str):
        self.report_date = report_date
        self.total_articles: int = 0
        self.analysis_engine: str = "python"
        self.category_counts: Dict[str, int] = {}
        self.top_keywords: List[Tuple[str, int]] = []
        self.hourly_distribution: Dict[int, int] = {}
        self.source_counts: Dict[str, int] = {}

    def to_dict(self) -> Dict[str, Any]:
        """리포트를 딕셔너리로 변환한다."""
        return {
            "report_date": self.report_date,
            "total_articles": self.total_articles,
            "analysis_engine": self.analysis_engine,
            "category_counts": self.category_counts,
            "top_keywords": [{"keyword": k, "count": c} for k, c in self.top_keywords],
            "hourly_distribution": self.hourly_distribution,
            "source_counts": self.source_counts,
        }

    def to_json(self) -> str:
        """리포트를 JSON 문자열로 변환한다."""
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2)


# ============================================================
# 리포트 생성기
# ============================================================


class DailyReportGenerator:
    """일간 뉴스 분석 리포트 생성기.

    HDFS에서 뉴스 데이터를 Spark로 분석하거나,
    PostgreSQL에서 직접 쿼리하여 리포트를 생성한다.
    """

    TOP_KEYWORD_COUNT = 10

    def __init__(
        self,
        hdfs_url: str = "http://localhost:9870",
        hdfs_user: str = "hdfs",
        hdfs_base_path: str = "/user/news/realtime/",
        db_config: Optional[Dict] = None,
        output_dir: str = "./daily_reports",
    ):
        self._hdfs_url = hdfs_url
        self._hdfs_user = hdfs_user
        self._hdfs_base_path = hdfs_base_path.rstrip("/") + "/"
        self._db_config = db_config or {}
        self._output_dir = output_dir
        self._spark = None

    def _get_spark(self) -> Any:
        """Spark 세션을 지연 초기화한다 (프로덕션 최적 설정)."""
        if self._spark is None:
            if SparkSession is None:
                raise RuntimeError("pyspark 패키지가 필요합니다: pip install pyspark")

            spark_ui_enabled = str(os.getenv("SPARK_UI_ENABLED", "")).strip().lower() in {
                "1",
                "true",
                "yes",
                "on",
            }
            spark_ui_port = str(os.getenv("SPARK_UI_PORT", "4040")).strip()

            spark_builder = (
                SparkSession.builder
                .appName("ANI-DailyNewsReport")
                .master("local[*]")
                .config("spark.driver.host", "localhost")
                .config("spark.driver.bindAddress", "127.0.0.1")
                # === 메모리 관리 ===
                .config("spark.driver.memory", "2g")
                .config("spark.executor.memory", "2g")
                .config("spark.driver.maxResultSize", "512m")
                .config("spark.memory.fraction", "0.8")
                .config("spark.memory.storageFraction", "0.3")
                # === Adaptive Query Execution (AQE) ===
                .config("spark.sql.adaptive.enabled", "true")
                .config("spark.sql.adaptive.coalescePartitions.enabled", "true")
                .config("spark.sql.adaptive.coalescePartitions.minPartitionSize", "1m")
                .config("spark.sql.adaptive.skewJoin.enabled", "true")
                .config("spark.sql.adaptive.skewJoin.skewedPartitionFactor", "5")
                .config("spark.sql.adaptive.localShuffleReader.enabled", "true")
                # === 셔플 최적화 ===
                .config("spark.sql.shuffle.partitions", "8")
                .config("spark.shuffle.compress", "true")
                .config("spark.shuffle.spill.compress", "true")
                # === 직렬화 ===
                .config("spark.serializer", "org.apache.spark.serializer.KryoSerializer")
                .config("spark.kryoserializer.buffer.max", "256m")
                # === I/O 최적화 ===
                .config("spark.sql.parquet.compression.codec", "snappy")
                .config("spark.sql.sources.partitionOverwriteMode", "dynamic")
                # === GC 튜닝 ===
                .config("spark.executor.extraJavaOptions", "-XX:+UseG1GC -XX:G1HeapRegionSize=16m")
                .config("spark.driver.extraJavaOptions", "-XX:+UseG1GC -XX:G1HeapRegionSize=16m")
            )
            if spark_ui_enabled:
                spark_builder = (
                    spark_builder
                    .config("spark.ui.enabled", "true")
                    .config("spark.ui.port", spark_ui_port)
                    .config("spark.ui.showConsoleProgress", "true")
                )
            else:
                spark_builder = spark_builder.config("spark.ui.enabled", "false")

            self._spark = spark_builder.getOrCreate()
        return self._spark

    def _get_db_connection(self):
        """PostgreSQL 연결을 생성한다."""
        if psycopg2 is None:
            raise RuntimeError("psycopg2 패키지가 필요합니다: pip install psycopg2-binary")

        return psycopg2.connect(
            host=self._db_config.get("host", "localhost"),
            port=self._db_config.get("port", "5432"),
            database=self._db_config.get("name", "custom_news"),
            user=self._db_config.get("user", "ssafy"),
            password=self._db_config.get("password", "ssafy"),
        )

    def _iter_keywords(self, article: Dict) -> List[str]:
        """기사에서 키워드를 리스트 형태로 정규화한다."""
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

        normalized: List[str] = []
        for keyword in parsed:
            if isinstance(keyword, str) and keyword.strip():
                normalized.append(keyword.strip())
        return normalized

    def _extract_domain(self, link: Any) -> str:
        """링크에서 도메인을 추출한다 (www 제거)."""
        if not link:
            return ""

        try:
            hostname = (urlparse(str(link).strip()).hostname or "").strip().lower()
        except Exception:
            return ""

        if hostname.startswith("www."):
            hostname = hostname[4:]
        return hostname

    def _resolve_source_name(self, article: Dict) -> str:
        """출처명을 우선순위(source_name > link domain > 미상)로 결정한다."""
        source_name = str(article.get("source_name") or "").strip()
        if source_name:
            return source_name

        domain = self._extract_domain(article.get("link"))
        if domain:
            return domain

        return "미상"

    def _build_hourly_distribution(self, articles: List[Dict]) -> Dict[int, int]:
        """시간대별 기사 분포를 생성한다."""
        hourly_counter = Counter()
        for article in articles:
            write_date = article.get("write_date")
            if write_date:
                try:
                    if isinstance(write_date, str):
                        dt = datetime.fromisoformat(write_date)
                    else:
                        dt = write_date
                    hourly_counter[dt.hour] += 1
                except (ValueError, TypeError, AttributeError):
                    pass
        return dict(sorted(hourly_counter.items()))

    def _build_source_counts(self, articles: List[Dict]) -> Dict[str, int]:
        """출처별 기사 수를 생성한다."""
        source_counter = Counter()
        for article in articles:
            source_counter[self._resolve_source_name(article)] += 1
        return dict(source_counter.most_common(10))

    # ============================================================
    # 데이터 수집
    # ============================================================

    def collect_from_db(self, report_date: str) -> List[Dict]:
        """PostgreSQL에서 해당 날짜의 기사를 조회한다.

        Args:
            report_date: 조회 날짜 (YYYY-MM-DD)

        Returns:
            기사 딕셔너리 리스트
        """
        conn = self._get_db_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT a.title, a.content, a.writer, a.write_date,
                       c.code AS category, s.name AS source_name
                FROM mynews_article a
                LEFT JOIN mynews_category c ON a.category_id = c.id
                LEFT JOIN mynews_source s ON a.source_id = s.id
                WHERE a.write_date::date = %s
                  AND a.deleted_at IS NULL
                ORDER BY a.write_date
                """,
                (report_date,),
            )

            columns = ["title", "content", "writer", "write_date", "category", "source_name"]
            rows = cursor.fetchall()
            cursor.close()

            return [dict(zip(columns, row)) for row in rows]
        finally:
            conn.close()

    def collect_from_hdfs(self, report_date: str) -> List[Dict]:
        """HDFS에서 해당 날짜의 기사를 수집한다.

        Args:
            report_date: 조회 날짜 (YYYY-MM-DD)

        Returns:
            기사 딕셔너리 리스트
        """
        try:
            from hdfs import InsecureClient
        except ImportError:
            raise RuntimeError("hdfs 패키지가 필요합니다: pip install hdfs")

        client = InsecureClient(self._hdfs_url, user=self._hdfs_user)
        articles = []

        date_prefix = report_date.replace("-", "")

        try:
            files = client.list(self._hdfs_base_path)
        except Exception as e:
            logger.warning("HDFS 디렉토리 목록 조회 실패: %s", e)
            return []

        for filename in files:
            if not filename.startswith(date_prefix):
                continue

            filepath = self._hdfs_base_path + filename
            try:
                with client.read(filepath, encoding="utf-8") as reader:
                    data = json.loads(reader.read())
                    articles.append(data)
            except Exception as e:
                logger.warning("HDFS 파일 읽기 실패 (%s): %s", filename, e)

        return articles

    # ============================================================
    # 분석
    # ============================================================

    def analyze(self, articles: List[Dict], report_date: str) -> DailyReport:
        """기사 목록을 분석하여 리포트를 생성한다.

        Args:
            articles: 기사 딕셔너리 리스트
            report_date: 리포트 날짜

        Returns:
            DailyReport 인스턴스
        """
        report = DailyReport(report_date)
        report.total_articles = len(articles)

        if not articles:
            return report

        # 카테고리별 기사 수
        category_counter = Counter()
        for article in articles:
            cat = article.get("category") or "미분류"
            category_counter[cat] += 1
        report.category_counts = dict(category_counter.most_common())

        # 키워드 빈도 분석
        keyword_counter = Counter()
        for article in articles:
            for keyword in self._iter_keywords(article):
                keyword_counter[keyword] += 1

        report.top_keywords = keyword_counter.most_common(self.TOP_KEYWORD_COUNT)

        report.hourly_distribution = self._build_hourly_distribution(articles)
        report.source_counts = self._build_source_counts(articles)

        return report

    def analyze_with_spark(self, articles: List[Dict], report_date: str) -> DailyReport:
        """Spark DataFrame으로 분석하여 리포트를 생성한다.

        Args:
            articles: 기사 딕셔너리 리스트
            report_date: 리포트 날짜

        Returns:
            DailyReport 인스턴스
        """
        report = DailyReport(report_date)
        report.total_articles = len(articles)

        if not articles:
            return report

        spark = self._get_spark()
        df = spark.createDataFrame(articles)

        # 카테고리별 기사 수
        cat_rows = (
            df.groupBy("category")
            .agg(count("*").alias("cnt"))
            .orderBy(desc("cnt"))
            .collect()
        )
        report.category_counts = {
            (row["category"] or "미분류"): row["cnt"] for row in cat_rows
        }

        # 키워드 분석 (keywords 컬럼이 있는 경우)
        if "keywords" in df.columns:
            try:
                kw_dtype = dict(df.dtypes).get("keywords", "")
                if kw_dtype.startswith("array"):
                    kw_df = df.select(explode(col("keywords")).alias("keyword"))
                else:
                    kw_df = df.withColumn(
                        "parsed_keywords",
                        from_json(col("keywords").cast("string"), ArrayType(StringType())),
                    ).select(explode("parsed_keywords").alias("keyword"))

                kw_rows = (
                    kw_df.groupBy("keyword")
                    .agg(count("*").alias("cnt"))
                    .orderBy(desc("cnt"))
                    .limit(self.TOP_KEYWORD_COUNT)
                    .collect()
                )
                report.top_keywords = [(row["keyword"], row["cnt"]) for row in kw_rows]
            except Exception as e:
                logger.warning("Spark 키워드 분석 실패, Python fallback 사용: %s", e)
                # Python fallback
                keyword_counter = Counter()
                for article in articles:
                    for keyword in self._iter_keywords(article):
                        keyword_counter[keyword] += 1
                report.top_keywords = keyword_counter.most_common(self.TOP_KEYWORD_COUNT)

        report.hourly_distribution = self._build_hourly_distribution(articles)
        report.source_counts = self._build_source_counts(articles)

        return report

    # ============================================================
    # 시각화
    # ============================================================

    def generate_chart(self, report: DailyReport, output_path: str) -> bool:
        """리포트를 PDF 차트로 생성한다.

        Args:
            report: 분석된 DailyReport
            output_path: PDF 저장 경로

        Returns:
            생성 성공 여부
        """
        if plt is None:
            logger.warning("matplotlib 미설치, 차트 생성 생략")
            return False

        if not report.top_keywords:
            logger.info("키워드 데이터 없음, 차트 생성 생략")
            return False

        try:
            fig, axes = plt.subplots(1, 2, figsize=(14, 6))

            # 1. 키워드 Top 10 바 차트
            keywords = [kw for kw, _ in report.top_keywords]
            counts = [c for _, c in report.top_keywords]

            ax1 = axes[0]
            ax1.barh(keywords[::-1], counts[::-1], color="#4A90D9")
            ax1.set_title(f"Top {len(keywords)} Keywords ({report.report_date})")
            ax1.set_xlabel("Count")

            # 2. 카테고리 파이 차트
            ax2 = axes[1]
            if report.category_counts:
                labels = list(report.category_counts.keys())[:8]
                sizes = [report.category_counts[k] for k in labels]
                ax2.pie(sizes, labels=labels, autopct="%1.1f%%", startangle=90)
                ax2.set_title(f"Category Distribution ({report.report_date})")
            else:
                ax2.text(0.5, 0.5, "No Data", ha="center", va="center")
                ax2.set_title("Category Distribution")

            fig.suptitle(
                f"Daily News Report — {report.report_date}\n"
                f"Total Articles: {report.total_articles}",
                fontsize=14, fontweight="bold",
            )
            plt.tight_layout()

            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            fig.savefig(output_path, format="pdf", bbox_inches="tight")
            plt.close(fig)

            logger.info("차트 생성 완료: %s", output_path)
            return True

        except Exception as e:
            logger.error("차트 생성 실패: %s", e)
            return False

    # ============================================================
    # 실행
    # ============================================================

    def run(
        self,
        report_date: Optional[str] = None,
        use_db: bool = False,
        use_spark: bool = False,
        dry_run: bool = False,
    ) -> DailyReport:
        """리포트 생성 배치를 실행한다.

        Args:
            report_date: 분석 대상 날짜 (기본: 어제)
            use_db: True면 PostgreSQL에서 데이터 조회
            use_spark: True면 Spark DataFrame으로 분석
            dry_run: True면 저장 없이 출력만

        Returns:
            DailyReport 인스턴스
        """
        if not report_date:
            report_date = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")

        logger.info("일간 리포트 생성 시작 (날짜: %s, DB모드: %s)", report_date, use_db)

        # 데이터 수집
        if use_db:
            articles = self.collect_from_db(report_date)
        else:
            articles = self.collect_from_hdfs(report_date)

        logger.info("수집된 기사: %d건", len(articles))

        # 분석
        analysis_engine = "python"
        if use_spark:
            if SparkSession is None:
                logger.warning("Spark가 설치되지 않아 Python 분석으로 fallback합니다.")
                report = self.analyze(articles, report_date)
            else:
                try:
                    report = self.analyze_with_spark(articles, report_date)
                    analysis_engine = "spark"
                except Exception as e:
                    logger.warning("Spark 분석 실패, Python fallback 사용: %s", e)
                    report = self.analyze(articles, report_date)
        else:
            report = self.analyze(articles, report_date)
        report.analysis_engine = analysis_engine

        # 출력
        logger.info("분석 결과:")
        logger.info("  분석 엔진: %s", report.analysis_engine)
        logger.info("  전체 기사: %d건", report.total_articles)
        logger.info("  카테고리: %s", report.category_counts)
        logger.info("  키워드 Top %d: %s", len(report.top_keywords), report.top_keywords)
        logger.info("  시간대 분포: %s", report.hourly_distribution)

        if dry_run:
            logger.info("[DRY-RUN] 저장 생략")
            return report

        # JSON 리포트 저장
        output_dir = Path(self._output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        json_path = output_dir / f"report_{report_date}.json"
        json_path.write_text(report.to_json(), encoding="utf-8")
        logger.info("JSON 리포트 저장: %s", json_path)

        # PDF 차트 생성
        pdf_path = output_dir / f"report_{report_date}.pdf"
        self.generate_chart(report, str(pdf_path))

        return report

    def close(self):
        """리소스를 정리한다."""
        if self._spark:
            self._spark.stop()
            self._spark = None


# ============================================================
# CLI 엔트리포인트
# ============================================================


def main():
    """커맨드라인 실행 엔트리포인트."""
    import config

    parser = argparse.ArgumentParser(description="Spark 일간 뉴스 분석 리포트")
    parser.add_argument("--date", type=str, default=None, help="분석 날짜 (YYYY-MM-DD, 기본: 어제)")
    parser.add_argument("--output-dir", type=str, default="./daily_reports", help="출력 디렉토리")
    parser.add_argument("--use-db", action="store_true", help="PostgreSQL에서 데이터 조회")
    parser.add_argument("--use-spark", action="store_true", help="Spark로 분석")
    parser.add_argument("--dry-run", action="store_true", help="저장 없이 출력만")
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
        output_dir=args.output_dir,
    )

    try:
        generator.run(
            report_date=args.date,
            use_db=args.use_db,
            use_spark=args.use_spark,
            dry_run=args.dry_run,
        )
    finally:
        generator.close()


if __name__ == "__main__":
    main()
