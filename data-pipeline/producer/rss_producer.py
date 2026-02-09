"""RSS 뉴스 수집 프로듀서

RSS 피드에서 뉴스를 파싱하여 Kafka 토픽으로 전송하는 프로듀서.
단독 실행(standalone) 모드와 Django management command 연동 모드를 모두 지원한다.

사용법 (단독 실행):
    python -m producer.rss_producer                 # 전체 카테고리 수집
    python -m producer.rss_producer --category IT_science  # 특정 카테고리
    python -m producer.rss_producer --dry-run       # 수집만, 전송 안 함
    python -m producer.rss_producer --once          # 1회 수집 후 종료
"""

import argparse
import json
import sys
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, Generator, List, Optional, Set
from urllib.parse import urlparse

# 프로젝트 루트를 sys.path에 추가 (단독 실행 시)
_project_root = str(Path(__file__).resolve().parent.parent)
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

from common.logger import get_logger

logger = get_logger("rss_producer")

# 선택적 의존 패키지 (모듈 레벨에서 import하여 테스트에서 패치 가능)
try:
    import feedparser
except ImportError:
    feedparser = None  # type: ignore

try:
    import requests
    from bs4 import BeautifulSoup
except ImportError:
    requests = None  # type: ignore
    BeautifulSoup = None  # type: ignore


# ============================================================
# RSS 피드 파서
# ============================================================


class RSSParser:
    """RSS 피드를 파싱하여 뉴스 항목을 추출한다."""

    def __init__(self, user_agent: str = "", timeout: int = 10):
        self.user_agent = user_agent
        self.timeout = timeout

    def parse_feed(self, url: str) -> Generator[Dict, None, None]:
        """RSS 피드 URL을 파싱하여 뉴스 항목을 제너레이터로 반환한다."""
        if feedparser is None:
            logger.error("feedparser 패키지가 필요합니다: pip install feedparser")
            return

        feed = feedparser.parse(url, agent=self.user_agent)

        if feed.bozo and not feed.entries:
            logger.warning("RSS 피드 파싱 오류: %s — %s", url, feed.bozo_exception)
            return

        for entry in feed.entries:
            yield self._extract_entry(entry)

    def _extract_entry(self, entry) -> Dict:
        """feedparser entry에서 필요한 필드를 추출한다."""
        # published 날짜 파싱
        published = ""
        if hasattr(entry, "published_parsed") and entry.published_parsed:
            published = datetime(*entry.published_parsed[:6]).isoformat()
        elif hasattr(entry, "updated_parsed") and entry.updated_parsed:
            published = datetime(*entry.updated_parsed[:6]).isoformat()

        # 작성자 추출
        author = ""
        if hasattr(entry, "author"):
            author = entry.author
        elif hasattr(entry, "source") and hasattr(entry.source, "title"):
            author = entry.source.title

        return {
            "title": getattr(entry, "title", ""),
            "link": getattr(entry, "link", ""),
            "summary": getattr(entry, "summary", ""),
            "published": published,
            "author": author,
            "source_name": self._extract_source_name(entry),
        }

    def _extract_source_name(self, entry) -> str:
        """RSS entry에서 뉴스 소스명을 추출한다."""
        if hasattr(entry, "source") and hasattr(entry.source, "title"):
            return entry.source.title
        return ""


# ============================================================
# 기사 본문 크롤러
# ============================================================


class ArticleCrawler:
    """기사 URL에서 본문을 크롤링한다."""

    def __init__(self, user_agent: str = "", timeout: int = 10, max_retries: int = 3):
        self.user_agent = user_agent
        self.timeout = timeout
        self.max_retries = max_retries

    def crawl(self, url: str) -> str:
        """기사 URL에서 본문 텍스트를 추출한다."""
        if requests is None or BeautifulSoup is None:
            logger.error("requests, beautifulsoup4 패키지가 필요합니다")
            return ""

        headers = {"User-Agent": self.user_agent} if self.user_agent else {}

        for attempt in range(1, self.max_retries + 1):
            try:
                response = requests.get(
                    url, headers=headers, timeout=self.timeout, allow_redirects=True
                )
                response.raise_for_status()

                soup = BeautifulSoup(response.text, "html.parser")
                return self._extract_content(soup)

            except Exception as e:
                logger.warning(
                    "본문 크롤링 실패 (시도 %d/%d): %s — %s",
                    attempt,
                    self.max_retries,
                    url,
                    e,
                )
                if attempt < self.max_retries:
                    time.sleep(1 * attempt)  # 지수 백오프

        return ""

    def _extract_content(self, soup) -> str:
        """HTML에서 기사 본문을 추출한다."""
        # 불필요한 태그 제거
        for tag in soup.find_all(["script", "style", "nav", "footer", "header", "aside"]):
            tag.decompose()

        # <article> 태그 우선 탐색
        article_tag = soup.find("article")
        if article_tag:
            paragraphs = article_tag.find_all("p")
            if paragraphs:
                return "\n\n".join(p.get_text(strip=True) for p in paragraphs if p.get_text(strip=True))

        # <p> 태그 전체에서 추출
        paragraphs = soup.find_all("p")
        content_parts = [p.get_text(strip=True) for p in paragraphs if len(p.get_text(strip=True)) > 20]
        return "\n\n".join(content_parts)


# ============================================================
# Kafka 프로듀서 래퍼 (confluent-kafka)
# ============================================================


class KafkaNewsProducer:
    """confluent-kafka 기반 뉴스 메시지 프로듀서.

    멱등성(idempotence)을 활성화하여 정확히 한 번(exactly-once) 전송을 보장한다.
    카테고리 코드를 파티션 키로 사용하여 같은 카테고리 기사가 동일 파티션에 저장된다.
    """

    def __init__(self, bootstrap_servers: str, topic: str):
        self.topic = topic
        self._producer = None
        self._bootstrap_servers = bootstrap_servers
        self._delivery_errors: List[str] = []

    def _get_producer(self):
        """confluent-kafka Producer를 지연 초기화한다."""
        if self._producer is None:
            try:
                from confluent_kafka import Producer
            except ImportError:
                logger.error("confluent-kafka 패키지가 필요합니다: pip install confluent-kafka")
                raise

            self._producer = Producer({
                'bootstrap.servers': self._bootstrap_servers,
                'acks': 'all',
                'retries': 3,
                'retry.backoff.ms': 1000,
                'enable.idempotence': True,
                'max.in.flight.requests.per.connection': 5,
                'compression.type': 'lz4',
                'linger.ms': 50,
                'batch.size': 65536,
                'delivery.timeout.ms': 30000,
            })
        return self._producer

    def _delivery_callback(self, err, msg):
        """메시지 전송 결과 콜백."""
        if err is not None:
            self._delivery_errors.append(str(err))
            logger.error("Kafka 전송 실패: %s", err)
        else:
            logger.debug(
                "Kafka 전송 성공: topic=%s, partition=%s, offset=%s",
                msg.topic(), msg.partition(), msg.offset(),
            )

    def send(self, message: Dict) -> bool:
        """단일 메시지를 Kafka 토픽으로 전송한다."""
        try:
            producer = self._get_producer()
            value = json.dumps(message, ensure_ascii=False).encode("utf-8")
            # 카테고리 코드를 파티션 키로 사용
            key = (message.get("category") or "unknown").encode("utf-8")

            self._delivery_errors.clear()
            producer.produce(
                self.topic,
                value=value,
                key=key,
                callback=self._delivery_callback,
            )
            # 즉시 전송 완료 대기
            producer.flush(timeout=10)

            return len(self._delivery_errors) == 0
        except Exception as e:
            logger.error("Kafka 전송 실패: %s", e)
            return False

    def flush(self):
        """버퍼에 남은 메시지를 모두 전송한다."""
        if self._producer:
            self._producer.flush()

    def close(self):
        """프로듀서를 종료한다."""
        if self._producer:
            self._producer.flush()
            self._producer = None


# ============================================================
# URL 중복 검사기
# ============================================================


class URLDeduplicator:
    """수집된 URL의 중복을 검사한다."""

    def __init__(self):
        # 메모리 기반 중복 검사용 세트
        self._seen_urls: Set[str] = set()
        self._lock = threading.Lock()

    def is_duplicate(self, url: str) -> bool:
        """URL이 이미 처리되었는지 확인한다."""
        normalized = self._normalize_url(url)
        with self._lock:
            if normalized in self._seen_urls:
                return True
            self._seen_urls.add(normalized)
            return False

    def add_existing_urls(self, urls: List[str]):
        """기존에 저장된 URL 목록을 중복 검사 세트에 추가한다."""
        with self._lock:
            for url in urls:
                self._seen_urls.add(self._normalize_url(url))

    def _normalize_url(self, url: str) -> str:
        """URL을 정규화한다 (쿼리 파라미터 정렬, 트레일링 슬래시 제거)."""
        parsed = urlparse(url)
        # 스킴 + 호스트 + 경로 (트레일링 슬래시 제거)
        normalized = f"{parsed.scheme}://{parsed.netloc}{parsed.path.rstrip('/')}"
        return normalized.lower()

    @property
    def seen_count(self) -> int:
        return len(self._seen_urls)


# ============================================================
# PostgreSQL 중복 검사기 (DB 기반)
# ============================================================


class PostgreSQLDeduplicator(URLDeduplicator):
    """PostgreSQL DB에서 기존 URL을 조회하여 중복 검사한다."""

    def __init__(self, db_config: Optional[Dict] = None):
        super().__init__()
        self._db_config = db_config

    def load_existing_urls(self):
        """DB에서 기존 기사 URL을 로드하여 중복 검사 세트에 추가한다."""
        if not self._db_config:
            logger.warning("DB 설정이 없어 기존 URL 로드를 건너뛱니다")
            return

        try:
            import psycopg2
        except ImportError:
            logger.warning("psycopg2 패키지가 없어 DB 중복 검사를 건너뛱니다")
            return

        try:
            conn = psycopg2.connect(
                host=self._db_config.get("host", "localhost"),
                port=self._db_config.get("port", "5432"),
                database=self._db_config.get("name", "custom_news"),
                user=self._db_config.get("user", "ssafy"),
                password=self._db_config.get("password", "ssafy"),
            )
            cursor = conn.cursor()
            cursor.execute("SELECT url FROM mynews_article WHERE deleted_at IS NULL")
            urls = [row[0] for row in cursor.fetchall()]
            self.add_existing_urls(urls)
            logger.info("DB에서 기존 URL %d건 로드 완료", len(urls))
            cursor.close()
            conn.close()
        except Exception as e:
            logger.warning("DB URL 로드 실패 (메모리 중복검사로 대체): %s", e)


# ============================================================
# RSS 뉴스 프로듀서 (메인 오케스트레이터)
# ============================================================


class RSSNewsProducer:
    """RSS 피드에서 뉴스를 수집하여 Kafka로 전송하는 프로듀서.

    Attributes:
        rss_feeds: 카테고리별 RSS 피드 URL 딕셔너리
        kafka_producer: Kafka 전송 인스턴스
        deduplicator: URL 중복 검사기
        parser: RSS 파싱기
        crawler: 기사 본문 크롤러
    """

    def __init__(
        self,
        rss_feeds: Dict[str, str],
        kafka_bootstrap_servers: str = "localhost:9092",
        kafka_topic: str = "news",
        db_config: Optional[Dict] = None,
        crawl_content: bool = False,
        user_agent: str = "",
        http_timeout: int = 10,
        http_max_retries: int = 3,
    ):
        self.rss_feeds = rss_feeds
        self.crawl_content = crawl_content

        self.parser = RSSParser(user_agent=user_agent, timeout=http_timeout)
        self.crawler = ArticleCrawler(
            user_agent=user_agent,
            timeout=http_timeout,
            max_retries=http_max_retries,
        )
        self.kafka_producer = KafkaNewsProducer(kafka_bootstrap_servers, kafka_topic)

        # DB 기반 중복 검사
        if db_config:
            self.deduplicator = PostgreSQLDeduplicator(db_config)
            self.deduplicator.load_existing_urls()
        else:
            self.deduplicator = URLDeduplicator()

    def collect_and_produce(
        self,
        category: Optional[str] = None,
        dry_run: bool = False,
    ) -> Dict[str, int]:
        """RSS 피드를 수집하고 Kafka로 전송한다.

        Args:
            category: 특정 카테고리만 수집 (None이면 전체)
            dry_run: True면 Kafka 전송 없이 수집 결과만 반환

        Returns:
            카테고리별 수집 건수 딕셔너리 + 요약 정보
        """
        # 수집 대상 카테고리 결정
        if category:
            if category not in self.rss_feeds:
                logger.error("알 수 없는 카테고리: %s (사용 가능: %s)", category, ", ".join(self.rss_feeds.keys()))
                return {"error": f"알 수 없는 카테고리: {category}"}
            feeds = {category: self.rss_feeds[category]}
        else:
            feeds = self.rss_feeds

        stats = {
            "total_parsed": 0,
            "total_new": 0,
            "total_sent": 0,
            "total_skipped": 0,
            "total_failed": 0,
            "by_category": {},
        }

        for cat_code, feed_url in feeds.items():
            cat_stats = self._collect_category(cat_code, feed_url, dry_run)
            stats["by_category"][cat_code] = cat_stats
            stats["total_parsed"] += cat_stats["parsed"]
            stats["total_new"] += cat_stats["new"]
            stats["total_sent"] += cat_stats["sent"]
            stats["total_skipped"] += cat_stats["skipped"]
            stats["total_failed"] += cat_stats["failed"]

        return stats

    def _collect_category(
        self, category: str, feed_url: str, dry_run: bool
    ) -> Dict[str, int]:
        """단일 카테고리의 RSS 피드를 수집한다."""
        logger.info("[%s] RSS 피드 수집 시작: %s", category, feed_url[:80])

        cat_stats = {"parsed": 0, "new": 0, "sent": 0, "skipped": 0, "failed": 0}

        for item in self.parser.parse_feed(feed_url):
            cat_stats["parsed"] += 1

            # URL 중복 검사
            if not item.get("link"):
                cat_stats["skipped"] += 1
                continue

            if self.deduplicator.is_duplicate(item["link"]):
                cat_stats["skipped"] += 1
                continue

            cat_stats["new"] += 1

            # 기사 본문 크롤링 (옵션)
            if self.crawl_content:
                item["content"] = self.crawler.crawl(item["link"])

            # 카테고리 코드 추가
            item["category"] = category
            item["collected_at"] = datetime.now().isoformat()

            if dry_run:
                logger.info(
                    "  [DRY-RUN] %s — %s", item["title"][:50], item["link"][:60]
                )
                cat_stats["sent"] += 1
            else:
                if self.kafka_producer.send(item):
                    cat_stats["sent"] += 1
                else:
                    cat_stats["failed"] += 1

        logger.info(
            "[%s] 수집 완료: 파싱 %d건, 신규 %d건, 전송 %d건, 스킵 %d건, 실패 %d건",
            category,
            cat_stats["parsed"],
            cat_stats["new"],
            cat_stats["sent"],
            cat_stats["skipped"],
            cat_stats["failed"],
        )
        return cat_stats

    def run_loop(
        self,
        category: Optional[str] = None,
        interval: int = 300,
        dry_run: bool = False,
    ):
        """주기적으로 RSS 피드를 수집하는 루프를 실행한다.

        Args:
            category: 특정 카테고리만 수집
            interval: 수집 간격 (초)
            dry_run: 전송 없이 수집만
        """
        logger.info("RSS 수집 루프 시작 (간격: %d초, dry_run: %s)", interval, dry_run)

        try:
            while True:
                stats = self.collect_and_produce(category=category, dry_run=dry_run)
                logger.info(
                    "수집 사이클 완료: 신규 %d건 / 전체 파싱 %d건",
                    stats.get("total_new", 0),
                    stats.get("total_parsed", 0),
                )
                logger.info("다음 수집까지 %d초 대기...", interval)
                time.sleep(interval)
        except KeyboardInterrupt:
            logger.info("사용자 중단 (Ctrl+C)")
        finally:
            self.kafka_producer.close()
            logger.info("프로듀서 종료")

    def close(self):
        """리소스를 정리한다."""
        self.kafka_producer.close()


# ============================================================
# CLI 엔트리포인트
# ============================================================


def main():
    """커맨드라인에서 직접 실행 시 엔트리포인트."""
    import config

    parser = argparse.ArgumentParser(description="RSS 뉴스 수집 프로듀서")
    parser.add_argument(
        "--category",
        type=str,
        default=None,
        help="수집할 카테고리 코드 (미지정 시 전체)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="실제 Kafka 전송 없이 수집 결과만 출력",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="1회 수집 후 종료 (기본: 루프 실행)",
    )
    parser.add_argument(
        "--crawl",
        action="store_true",
        help="기사 본문 크롤링 활성화",
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=config.RSS_POLL_INTERVAL,
        help=f"수집 간격 초 (기본: {config.RSS_POLL_INTERVAL})",
    )

    args = parser.parse_args()

    # DB 설정
    db_config = {
        "host": config.DB_HOST,
        "port": config.DB_PORT,
        "name": config.DB_NAME,
        "user": config.DB_USERNAME,
        "password": config.DB_PASSWORD,
    }

    producer = RSSNewsProducer(
        rss_feeds=config.RSS_FEEDS,
        kafka_bootstrap_servers=config.KAFKA_BOOTSTRAP_SERVERS,
        kafka_topic=config.KAFKA_TOPIC_NEWS,
        db_config=db_config,
        crawl_content=args.crawl,
        user_agent=config.HTTP_USER_AGENT,
        http_timeout=config.HTTP_TIMEOUT,
        http_max_retries=config.HTTP_MAX_RETRIES,
    )

    if args.once:
        stats = producer.collect_and_produce(
            category=args.category, dry_run=args.dry_run
        )
        _print_stats(stats)
        producer.close()
    else:
        producer.run_loop(
            category=args.category,
            interval=args.interval,
            dry_run=args.dry_run,
        )


def _print_stats(stats: Dict):
    """수집 통계를 출력한다."""
    print("\n" + "=" * 50)
    print("RSS 수집 결과")
    print("=" * 50)
    print(f"  전체 파싱:  {stats.get('total_parsed', 0):,}건")
    print(f"  신규 수집:  {stats.get('total_new', 0):,}건")
    print(f"  전송 성공:  {stats.get('total_sent', 0):,}건")
    print(f"  중복 스킵:  {stats.get('total_skipped', 0):,}건")
    print(f"  전송 실패:  {stats.get('total_failed', 0):,}건")
    print("-" * 50)
    for cat, cat_stats in stats.get("by_category", {}).items():
        print(f"  [{cat}] 파싱: {cat_stats['parsed']}, 신규: {cat_stats['new']}, 전송: {cat_stats['sent']}")
    print("=" * 50)


if __name__ == "__main__":
    main()
