"""RSS 뉴스 수집 Django 관리 커맨드

RSS 피드에서 뉴스를 수집하여 Kafka 토픽으로 전송하거나 DB에 직접 저장한다.
data-pipeline/producer/rss_producer.py의 Django ORM 연동 래퍼.

사용법:
    python manage.py collect_news                      # 전체 카테고리 수집 → Kafka
    python manage.py collect_news --category IT_science # 특정 카테고리만
    python manage.py collect_news --dry-run             # 수집만, 전송 안 함
    python manage.py collect_news --direct              # Kafka 없이 DB 직접 저장
"""

import json
import logging
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional, Set
from urllib.parse import urlparse

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

logger = logging.getLogger("common")

# 카테고리별 Google News RSS 피드 URL
RSS_FEEDS = {
    "IT_science": "https://news.google.com/rss/topics/CAAqIggKIhxDQkFTRHdvSkwyMHZNR1ptZHpWbUVnSnJieWdBUAE?hl=ko&gl=KR&ceid=KR:ko",
    "economy": "https://news.google.com/rss/topics/CAAqIggKIhxDQkFTRHdvSkwyMHZNRGx6TVdZU0FtdHlLQUFQAQ?hl=ko&gl=KR&ceid=KR:ko",
    "society": "https://news.google.com/rss/topics/CAAqIggKIhxDQkFTRHdvSkwyMHZNRFp0Y2pJU0FtdHlLQUFQAQ?hl=ko&gl=KR&ceid=KR:ko",
    "life_culture": "https://news.google.com/rss/topics/CAAqIggKIhxDQkFTRHdvSkwyMHZNR3B6Y1RnU0FtdHlLQUFQAQ?hl=ko&gl=KR&ceid=KR:ko",
    "world": "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx1YlY4U0FtdHlHZ0pMVWlnQVAB?hl=ko&gl=KR&ceid=KR:ko",
    "politics": "https://news.google.com/rss/topics/CAAqIQgKIhtDQkFTRGdvSUwyMHZNRFZ4ZERJU0FtdHlLQUFQAQ?hl=ko&gl=KR&ceid=KR:ko",
    "sports": "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRFp1ZEdvU0FtdHlHZ0pMVWlnQVAB?hl=ko&gl=KR&ceid=KR:ko",
    "entertainment": "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNREpxYW5RU0FtdHlHZ0pMVWlnQVAB?hl=ko&gl=KR&ceid=KR:ko",
}


def _normalize_url(url: str) -> str:
    """URL을 정규화한다."""
    parsed = urlparse(url)
    normalized = f"{parsed.scheme}://{parsed.netloc}{parsed.path.rstrip('/')}"
    return normalized.lower()


class Command(BaseCommand):
    help = "RSS 피드에서 뉴스를 수집하여 Kafka 토픽으로 전송하거나 DB에 직접 저장한다"

    def add_arguments(self, parser):
        parser.add_argument(
            "--category",
            type=str,
            default=None,
            help="수집할 카테고리 코드 (미지정 시 전체). "
            f"사용 가능: {', '.join(RSS_FEEDS.keys())}",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="실제 전송/저장 없이 수집 결과만 출력",
        )
        parser.add_argument(
            "--direct",
            action="store_true",
            help="Kafka 없이 Django ORM으로 DB에 직접 저장",
        )
        parser.add_argument(
            "--crawl",
            action="store_true",
            help="기사 본문 크롤링 활성화 (시간 소요 증가)",
        )
        parser.add_argument(
            "--limit",
            type=int,
            default=0,
            help="카테고리당 최대 수집 건수 (0=무제한)",
        )

    def handle(self, *args, **options):
        category = options["category"]
        dry_run = options["dry_run"]
        direct = options["direct"]
        crawl = options["crawl"]
        limit = options["limit"]

        # 카테고리 검증
        if category and category not in RSS_FEEDS:
            self.stderr.write(
                self.style.ERROR(
                    f"알 수 없는 카테고리: {category}\n"
                    f"사용 가능: {', '.join(RSS_FEEDS.keys())}"
                )
            )
            return

        # feedparser 패키지 확인
        try:
            import feedparser
        except ImportError:
            self.stderr.write(
                self.style.ERROR(
                    "feedparser 패키지가 필요합니다: pip install feedparser"
                )
            )
            return

        # 수집 대상 피드 결정
        feeds = {category: RSS_FEEDS[category]} if category else RSS_FEEDS

        # DB에서 기존 URL 로드 (중복 검사용)
        existing_urls = self._load_existing_urls()
        self.stdout.write(f"기존 기사 URL {len(existing_urls):,}건 로드 완료")

        # 수집 실행
        stats = {
            "total_parsed": 0,
            "total_new": 0,
            "total_saved": 0,
            "total_skipped": 0,
            "total_failed": 0,
            "by_category": {},
        }

        for cat_code, feed_url in feeds.items():
            cat_stats = self._collect_category(
                feedparser=feedparser,
                category=cat_code,
                feed_url=feed_url,
                existing_urls=existing_urls,
                dry_run=dry_run,
                direct=direct,
                crawl=crawl,
                limit=limit,
            )
            stats["by_category"][cat_code] = cat_stats
            stats["total_parsed"] += cat_stats["parsed"]
            stats["total_new"] += cat_stats["new"]
            stats["total_saved"] += cat_stats["saved"]
            stats["total_skipped"] += cat_stats["skipped"]
            stats["total_failed"] += cat_stats["failed"]

        # 결과 출력
        self._print_stats(stats, dry_run)

    def _load_existing_urls(self) -> Set[str]:
        """DB에서 기존 기사 URL을 로드한다."""
        try:
            from articles.models import Article

            urls = Article.objects.filter(
                deleted_at__isnull=True
            ).values_list("url", flat=True)
            return {_normalize_url(url) for url in urls}
        except Exception as e:
            logger.warning("기존 URL 로드 실패: %s", e)
            return set()

    def _collect_category(
        self,
        feedparser,
        category: str,
        feed_url: str,
        existing_urls: Set[str],
        dry_run: bool,
        direct: bool,
        crawl: bool,
        limit: int,
    ) -> Dict:
        """단일 카테고리의 RSS 피드를 수집한다."""
        self.stdout.write(f"\n[{category}] RSS 피드 수집 중...")

        cat_stats = {"parsed": 0, "new": 0, "saved": 0, "skipped": 0, "failed": 0}

        feed = feedparser.parse(feed_url)

        if feed.bozo and not feed.entries:
            self.stderr.write(
                self.style.WARNING(
                    f"  [{category}] RSS 파싱 오류: {feed.bozo_exception}"
                )
            )
            return cat_stats

        for entry in feed.entries:
            cat_stats["parsed"] += 1

            # 수집 제한 확인
            if limit and cat_stats["new"] >= limit:
                break

            # URL 추출 및 중복 검사
            link = getattr(entry, "link", "")
            if not link:
                cat_stats["skipped"] += 1
                continue

            normalized_link = _normalize_url(link)
            if normalized_link in existing_urls:
                cat_stats["skipped"] += 1
                continue

            # 신규 기사
            existing_urls.add(normalized_link)
            cat_stats["new"] += 1

            # 기사 데이터 구성
            news_item = self._build_news_item(entry, category, crawl)

            if dry_run:
                self.stdout.write(
                    f"  [DRY-RUN] {news_item['title'][:50]} — {link[:60]}"
                )
                cat_stats["saved"] += 1
            elif direct:
                # Django ORM으로 직접 저장
                if self._save_to_db(news_item):
                    cat_stats["saved"] += 1
                else:
                    cat_stats["failed"] += 1
            else:
                # Kafka로 전송
                if self._send_to_kafka(news_item):
                    cat_stats["saved"] += 1
                else:
                    cat_stats["failed"] += 1

        self.stdout.write(
            f"  [{category}] 파싱: {cat_stats['parsed']}건, "
            f"신규: {cat_stats['new']}건, "
            f"저장: {cat_stats['saved']}건, "
            f"스킵: {cat_stats['skipped']}건"
        )
        return cat_stats

    def _build_news_item(self, entry, category: str, crawl: bool) -> Dict:
        """feedparser entry에서 뉴스 아이템 딕셔너리를 구성한다."""
        # 날짜 파싱
        published = None
        if hasattr(entry, "published_parsed") and entry.published_parsed:
            published = datetime(*entry.published_parsed[:6])
        elif hasattr(entry, "updated_parsed") and entry.updated_parsed:
            published = datetime(*entry.updated_parsed[:6])

        # 작성자 추출
        author = getattr(entry, "author", "")
        source_name = ""
        if hasattr(entry, "source") and hasattr(entry.source, "title"):
            source_name = entry.source.title
            if not author:
                author = source_name

        news_item = {
            "title": getattr(entry, "title", ""),
            "link": getattr(entry, "link", ""),
            "summary": getattr(entry, "summary", ""),
            "published": published.isoformat() if published else None,
            "author": author,
            "source_name": source_name,
            "category": category,
            "content": "",
            "collected_at": timezone.now().isoformat(),
        }

        # 기사 본문 크롤링 (옵션)
        if crawl and news_item["link"]:
            news_item["content"] = self._crawl_article(news_item["link"])

        return news_item

    def _crawl_article(self, url: str) -> str:
        """기사 URL에서 본문을 크롤링한다."""
        try:
            import requests
            from bs4 import BeautifulSoup
        except ImportError:
            logger.warning("requests/beautifulsoup4 없이 크롤링 불가")
            return ""

        try:
            headers = {
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/131.0.0.0 Safari/537.36"
                )
            }
            response = requests.get(url, headers=headers, timeout=10)
            response.raise_for_status()

            soup = BeautifulSoup(response.text, "html.parser")

            # 불필요한 태그 제거
            for tag in soup.find_all(["script", "style", "nav", "footer", "header"]):
                tag.decompose()

            # <article> 태그 우선 탐색
            article_tag = soup.find("article")
            target = article_tag if article_tag else soup

            paragraphs = target.find_all("p")
            content_parts = [
                p.get_text(strip=True)
                for p in paragraphs
                if len(p.get_text(strip=True)) > 20
            ]
            return "\n\n".join(content_parts)

        except Exception as e:
            logger.warning("본문 크롤링 실패: %s — %s", url[:60], e)
            return ""

    def _save_to_db(self, news_item: Dict) -> bool:
        """Django ORM으로 기사를 직접 저장한다."""
        try:
            from articles.models import Article, Category, Source

            # 카테고리 조회
            category = None
            try:
                category = Category.objects.get(code=news_item["category"])
            except Category.DoesNotExist:
                logger.warning("카테고리 없음: %s", news_item["category"])

            # 소스 조회/생성
            source = None
            if news_item.get("source_name"):
                source, _ = Source.objects.get_or_create(
                    name=news_item["source_name"],
                    defaults={
                        "domain": urlparse(news_item["link"]).netloc,
                    },
                )

            # 기사 저장
            write_date = timezone.now()
            if news_item.get("published"):
                try:
                    write_date = datetime.fromisoformat(news_item["published"])
                    if timezone.is_naive(write_date):
                        write_date = timezone.make_aware(write_date)
                except (ValueError, TypeError):
                    pass

            Article.objects.create(
                title=news_item["title"],
                summary=news_item.get("summary", "")[:500],
                content=news_item.get("content", "") or news_item.get("summary", ""),
                url=news_item["link"],
                writer=news_item.get("author", ""),
                write_date=write_date,
                category=category,
                source=source,
            )
            return True

        except Exception as e:
            logger.error("DB 저장 실패: %s — %s", news_item.get("title", "")[:30], e)
            return False

    def _send_to_kafka(self, news_item: Dict) -> bool:
        """Kafka 토픽으로 메시지를 전송한다."""
        try:
            from kafka import KafkaProducer
        except ImportError:
            self.stderr.write(
                self.style.ERROR(
                    "kafka-python 패키지가 필요합니다: pip install kafka-python\n"
                    "Kafka 없이 사용하려면 --direct 플래그를 추가하세요."
                )
            )
            return False

        if not hasattr(self, "_kafka_producer"):
            try:
                self._kafka_producer = KafkaProducer(
                    bootstrap_servers=getattr(
                        settings, "KAFKA_BOOTSTRAP_SERVERS", "localhost:9092"
                    ),
                    value_serializer=lambda v: json.dumps(
                        v, ensure_ascii=False
                    ).encode("utf-8"),
                    retries=3,
                    acks="all",
                )
            except Exception as e:
                self.stderr.write(
                    self.style.ERROR(f"Kafka 연결 실패: {e}\n--direct 플래그로 DB 직접 저장을 사용하세요.")
                )
                return False

        try:
            topic = getattr(settings, "KAFKA_TOPIC_NEWS", "news")
            future = self._kafka_producer.send(topic, value=news_item)
            future.get(timeout=10)
            return True
        except Exception as e:
            logger.error("Kafka 전송 실패: %s", e)
            return False

    def _print_stats(self, stats: Dict, dry_run: bool):
        """수집 결과를 요약 출력한다."""
        mode = "[DRY-RUN] " if dry_run else ""

        self.stdout.write(f"\n{'=' * 50}")
        self.stdout.write(f"{mode}RSS 뉴스 수집 결과")
        self.stdout.write(f"{'=' * 50}")
        self.stdout.write(f"  전체 파싱:  {stats['total_parsed']:,}건")
        self.stdout.write(f"  신규 수집:  {stats['total_new']:,}건")
        self.stdout.write(f"  저장 성공:  {stats['total_saved']:,}건")
        self.stdout.write(f"  중복 스킵:  {stats['total_skipped']:,}건")
        self.stdout.write(f"  저장 실패:  {stats['total_failed']:,}건")
        self.stdout.write(f"{'-' * 50}")
        for cat, cat_stats in stats["by_category"].items():
            self.stdout.write(
                f"  [{cat}] "
                f"파싱: {cat_stats['parsed']}, "
                f"신규: {cat_stats['new']}, "
                f"저장: {cat_stats['saved']}"
            )
        self.stdout.write(f"{'=' * 50}")

        if stats["total_failed"] > 0:
            self.stderr.write(
                self.style.WARNING(
                    f"  경고: {stats['total_failed']}건 저장 실패"
                )
            )
