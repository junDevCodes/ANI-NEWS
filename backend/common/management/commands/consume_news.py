"""Kafka 뉴스 컨슈머 Django 관리 커맨드

Kafka 토픽에서 뉴스 메시지를 소비하여 Django ORM으로 DB에 저장하고,
Elasticsearch에 인덱싱한다.

사용법:
    python manage.py consume_news                    # 전체 저장소 (PG+ES)
    python manage.py consume_news --max-messages 10  # 10건 처리 후 종료
    python manage.py consume_news --dry-run          # 저장 없이 출력만
    python manage.py consume_news --skip-es          # ES 인덱싱 제외
"""

import json
import logging
from datetime import datetime
from typing import Dict, Optional
from urllib.parse import urlparse

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

logger = logging.getLogger("common")


class Command(BaseCommand):
    help = "Kafka 토픽에서 뉴스 메시지를 소비하여 DB/ES에 저장한다"

    def add_arguments(self, parser):
        parser.add_argument(
            "--max-messages",
            type=int,
            default=0,
            help="최대 처리 건수 (0=무제한, timeout 후 자동 종료)",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="저장 없이 메시지만 출력",
        )
        parser.add_argument(
            "--skip-es",
            action="store_true",
            help="Elasticsearch 인덱싱 제외",
        )
        parser.add_argument(
            "--group-id",
            type=str,
            default="django-news-processor",
            help="Consumer 그룹 ID (기본: django-news-processor)",
        )
        parser.add_argument(
            "--timeout",
            type=int,
            default=10000,
            help="메시지 대기 타임아웃 ms (기본: 10000)",
        )

    def handle(self, *args, **options):
        max_messages = options["max_messages"]
        dry_run = options["dry_run"]
        skip_es = options["skip_es"]
        group_id = options["group_id"]
        timeout = options["timeout"]

        try:
            from kafka import KafkaConsumer
        except ImportError:
            self.stderr.write(
                self.style.ERROR(
                    "kafka-python 패키지가 필요합니다: pip install kafka-python"
                )
            )
            return

        # Kafka Consumer 생성
        bootstrap_servers = getattr(settings, "KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
        topic = getattr(settings, "KAFKA_TOPIC_NEWS", "news")

        self.stdout.write(f"Consumer 시작 (topic={topic}, group={group_id})")

        try:
            consumer = KafkaConsumer(
                topic,
                bootstrap_servers=bootstrap_servers,
                group_id=group_id,
                auto_offset_reset="earliest",
                enable_auto_commit=True,
                value_deserializer=lambda m: json.loads(m.decode("utf-8")),
                consumer_timeout_ms=timeout,
            )
        except Exception as e:
            self.stderr.write(self.style.ERROR(f"Kafka 연결 실패: {e}"))
            return

        # 처리 통계
        stats = {"consumed": 0, "saved": 0, "skipped": 0, "failed": 0, "es_ok": 0, "es_fail": 0}

        try:
            for kafka_msg in consumer:
                stats["consumed"] += 1
                message = kafka_msg.value

                title = message.get("title", "???")[:50]
                self.stdout.write(f"[{stats['consumed']}] 수신: {title}")

                if dry_run:
                    self.stdout.write(f"  [DRY-RUN] {json.dumps(message, ensure_ascii=False)[:200]}")
                    stats["saved"] += 1
                else:
                    # Django ORM으로 저장
                    db_id = self._save_to_db(message)
                    if db_id:
                        stats["saved"] += 1
                        # ES 인덱싱
                        if not skip_es:
                            if self._index_to_es(message, db_id):
                                stats["es_ok"] += 1
                            else:
                                stats["es_fail"] += 1
                    elif db_id is None:
                        stats["skipped"] += 1  # 중복 URL
                    else:
                        stats["failed"] += 1

                # 최대 건수 확인
                if max_messages and stats["consumed"] >= max_messages:
                    self.stdout.write(f"최대 처리 건수 도달 ({max_messages}건)")
                    break

        except KeyboardInterrupt:
            self.stdout.write("\n사용자 중단 (Ctrl+C)")
        finally:
            consumer.close()
            self._print_stats(stats, dry_run)

    def _save_to_db(self, message: Dict) -> Optional[int]:
        """Django ORM으로 기사를 DB에 저장한다. 중복이면 None, 실패면 False."""
        try:
            from articles.models import Article, Category, Source

            # URL 중복 확인
            url = message.get("link", "")
            if Article.objects.filter(url=url).exists():
                return None

            # 카테고리 조회
            category = None
            cat_code = message.get("category", "")
            if cat_code:
                try:
                    category = Category.objects.get(code=cat_code)
                except Category.DoesNotExist:
                    pass

            # 소스 조회/생성
            source = None
            source_name = message.get("source_name", "")
            if source_name:
                source, _ = Source.objects.get_or_create(
                    name=source_name,
                    defaults={"domain": urlparse(url).netloc},
                )

            # 날짜 파싱
            write_date = timezone.now()
            if message.get("published"):
                try:
                    write_date = datetime.fromisoformat(message["published"])
                    if timezone.is_naive(write_date):
                        write_date = timezone.make_aware(write_date)
                except (ValueError, TypeError):
                    pass

            article = Article.objects.create(
                title=message.get("title", ""),
                summary=message.get("summary", "")[:500],
                content=message.get("content", "") or message.get("summary", ""),
                url=url,
                writer=message.get("author", ""),
                write_date=write_date,
                category=category,
                source=source,
            )
            return article.id

        except Exception as e:
            logger.error("DB 저장 실패: %s", e)
            return False

    def _index_to_es(self, message: Dict, db_id: int) -> bool:
        """기사를 Elasticsearch에 인덱싱한다."""
        try:
            from elasticsearch import Elasticsearch

            es_url = getattr(settings, "ES_URL", None)
            if not es_url:
                return False

            es = Elasticsearch(es_url, request_timeout=5)
            if not es.ping():
                return False

            index_name = getattr(settings, "ES_INDEX_NAME", "news")
            doc = {
                "id": db_id,
                "title": message.get("title", ""),
                "summary": message.get("summary", ""),
                "content": message.get("content", "") or message.get("summary", ""),
                "writer": message.get("author", ""),
                "write_date": message.get("published"),
                "category_name": message.get("category", ""),
                "category_label": message.get("category_label", "") or message.get("category", ""),
                "source_name": message.get("source_name", ""),
                "url": message.get("link", ""),
                "view_count": 0,
                "like_count": 0,
            }
            es.index(index=index_name, id=str(db_id), document=doc)
            return True

        except Exception as e:
            logger.error("ES 인덱싱 실패: %s", e)
            return False

    def _print_stats(self, stats: Dict, dry_run: bool):
        """처리 통계를 출력한다."""
        mode = "[DRY-RUN] " if dry_run else ""
        self.stdout.write(f"\n{'=' * 50}")
        self.stdout.write(f"{mode}Consumer 처리 결과")
        self.stdout.write(f"{'=' * 50}")
        self.stdout.write(f"  전체 소비:    {stats['consumed']:,}건")
        self.stdout.write(f"  DB 저장:      {stats['saved']:,}건")
        self.stdout.write(f"  중복 스킵:    {stats['skipped']:,}건")
        self.stdout.write(f"  DB 실패:      {stats['failed']:,}건")
        self.stdout.write(f"  ES 성공:      {stats['es_ok']:,}건")
        self.stdout.write(f"  ES 실패:      {stats['es_fail']:,}건")
        self.stdout.write(f"{'=' * 50}")
