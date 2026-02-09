"""Medallion 아키텍처 레이어 간 데이터 변환기.

Bronze(원시 JSON) → Silver(정제 Parquet) → Gold(분석 집계) 3단계 변환을 담당한다.
Spark DataFrame 또는 Python 기반 변환을 지원한다.
"""

import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

_root = str(Path(__file__).resolve().parent.parent)
if _root not in sys.path:
    sys.path.insert(0, _root)

from common.logger import get_logger

logger = get_logger("medallion_transformer")

try:
    from pyspark.sql import SparkSession
    from pyspark.sql.functions import (
        coalesce,
        col,
        count,
        current_timestamp,
        desc,
        row_number,
        to_timestamp,
    )
    from pyspark.sql.window import Window
except ImportError:
    SparkSession = None  # type: ignore


class MedallionTransformer:
    """Medallion 아키텍처 레이어 간 데이터 변환기.

    Bronze(원시 JSON) → Silver(정제 Parquet) → Gold(분석 집계) 변환을 수행한다.
    """

    def __init__(
        self,
        hdfs_url: str = "http://localhost:9870",
        hdfs_user: str = "hdfs",
        spark: Optional[Any] = None,
    ):
        self._hdfs_url = hdfs_url
        self._hdfs_user = hdfs_user
        self._spark = spark

    def _get_spark(self) -> Any:
        """Spark 세션을 반환한다."""
        if self._spark is None:
            if SparkSession is None:
                raise RuntimeError("pyspark가 필요합니다: pip install pyspark")
            self._spark = (
                SparkSession.builder
                .appName("ANI-MedallionTransformer")
                .master("local[*]")
                .config("spark.driver.host", "localhost")
                .config("spark.driver.bindAddress", "127.0.0.1")
                .config("spark.ui.enabled", "false")
                .config("spark.sql.adaptive.enabled", "true")
                .getOrCreate()
            )
        return self._spark

    def bronze_to_silver_python(
        self,
        articles: List[Dict],
        output_path: Optional[str] = None,
    ) -> List[Dict]:
        """Python 기반 Bronze→Silver 변환.

        수행 작업:
        1. 필수 필드 검증 (title, url)
        2. URL 기반 중복 제거 (최신 우선)
        3. NULL 필드 기본값 채우기
        4. 키워드 정규화
        """
        if not articles:
            return []

        # URL 기반 중복 제거 (마지막 것 유지)
        seen_urls = {}
        for article in articles:
            url = article.get("link") or article.get("url") or ""
            if not url:
                continue
            # title 없으면 건너뜀
            if not article.get("title"):
                continue
            seen_urls[url] = article

        silver_articles = []
        for url, article in seen_urls.items():
            silver = {
                "title": str(article.get("title", ""))[:300],
                "url": url,
                "summary": str(article.get("summary", ""))[:500],
                "content": str(article.get("content", ""))[:20000],
                "category": article.get("category") or "미분류",
                "writer": article.get("writer") or article.get("author") or "",
                "write_date": article.get("write_date") or article.get("published") or "",
                "source_name": article.get("source_name") or "",
                "keywords": self._normalize_keywords(article.get("keywords", [])),
            }
            silver_articles.append(silver)

        logger.info(
            "Bronze→Silver 변환: %d → %d건 (중복 제거: %d건)",
            len(articles),
            len(silver_articles),
            len(articles) - len(silver_articles),
        )

        # 파일 저장 (선택)
        if output_path:
            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            with open(output_path, "w", encoding="utf-8") as f:
                json.dump(silver_articles, f, ensure_ascii=False, indent=2)
            logger.info("Silver 데이터 저장: %s (%d건)", output_path, len(silver_articles))

        return silver_articles

    def _normalize_keywords(self, keywords) -> List[str]:
        """키워드를 정규화한다."""
        if isinstance(keywords, str):
            try:
                keywords = json.loads(keywords)
            except (json.JSONDecodeError, TypeError):
                keywords = [k.strip() for k in keywords.split(",") if k.strip()]

        if not isinstance(keywords, list):
            return []

        normalized = []
        seen = set()
        for kw in keywords:
            if isinstance(kw, str):
                kw = kw.strip()[:50]
                if kw and kw.lower() not in seen:
                    seen.add(kw.lower())
                    normalized.append(kw)

        return normalized[:20]

    def bronze_to_silver_spark(
        self,
        articles: List[Dict],
        output_path: Optional[str] = None,
    ) -> int:
        """Spark 기반 Bronze→Silver 변환.

        수행 작업:
        1. JSON → DataFrame 변환
        2. 스키마 강제 적용
        3. URL 기반 중복 제거 (최신 우선)
        4. Parquet 파티셔닝 저장
        """
        if not articles:
            return 0

        spark = self._get_spark()
        df = spark.createDataFrame(articles)

        # 스키마 강제 (link→url 변환 포함)
        url_col = col("url") if "url" in df.columns else col("link").alias("url")
        write_date_col = (
            coalesce(to_timestamp("write_date"), to_timestamp("published"), current_timestamp())
            if "write_date" in df.columns
            else current_timestamp()
        )

        df = df.select(
            col("title").cast("string"),
            url_col.cast("string").alias("url"),
            col("summary").cast("string") if "summary" in df.columns else col("title").alias("summary"),
            col("category").cast("string") if "category" in df.columns else col("title").alias("category"),
            write_date_col.alias("write_date"),
        )

        # URL 기반 중복 제거 (최신 우선)
        w = Window.partitionBy("url").orderBy(desc("write_date"))
        df = df.withColumn("_rn", row_number().over(w)).filter(col("_rn") == 1).drop("_rn")

        count_result = df.count()

        # Parquet 저장 (선택)
        if output_path:
            df.write.mode("overwrite").partitionBy("category").parquet(output_path)
            logger.info("Silver Parquet 저장: %s (%d건)", output_path, count_result)

        return count_result

    def close(self):
        """리소스를 정리한다."""
        if self._spark:
            self._spark.stop()
            self._spark = None
