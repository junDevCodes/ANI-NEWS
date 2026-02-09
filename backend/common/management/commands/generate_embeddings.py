"""OpenAI 임베딩 생성 Django 관리 커맨드

임베딩이 없는 기사에 대해 OpenAI text-embedding-3-small 모델로 벡터를 생성하여
pgvector에 저장한다.

사용법:
    python manage.py generate_embeddings                    # 전체 (기본 50건)
    python manage.py generate_embeddings --batch-size 100   # 100건 배치
    python manage.py generate_embeddings --since 2026-02-01 # 특정 날짜 이후
    python manage.py generate_embeddings --dry-run          # 저장 없이 출력만
    python manage.py generate_embeddings --force            # 기존 임베딩 재생성
"""

import time
import logging
from datetime import datetime
from typing import List, Optional

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

logger = logging.getLogger("common")

try:
    import openai
except ImportError:
    openai = None  # type: ignore


class Command(BaseCommand):
    help = "임베딩이 없는 기사에 대해 OpenAI 임베딩을 생성하여 저장한다"

    # 모델 설정
    MODEL = "text-embedding-3-small"
    DIMENSIONS = 1536
    MAX_TEXT_LENGTH = 8000
    MAX_BATCH_INPUT = 100
    MAX_RETRIES = 3
    RETRY_DELAY = 2.0
    RATE_LIMIT_DELAY = 0.1

    def add_arguments(self, parser):
        parser.add_argument(
            "--batch-size",
            type=int,
            default=50,
            help="한번에 처리할 기사 수 (기본: 50)",
        )
        parser.add_argument(
            "--since",
            type=str,
            default=None,
            help="이 날짜 이후 기사만 처리 (YYYY-MM-DD)",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="저장 없이 대상 기사만 출력",
        )
        parser.add_argument(
            "--force",
            action="store_true",
            help="기존 임베딩이 있는 기사도 재생성",
        )

    def handle(self, *args, **options):
        batch_size = options["batch_size"]
        since = options["since"]
        dry_run = options["dry_run"]
        force = options["force"]

        # OpenAI 패키지 확인
        if openai is None:
            raise CommandError("openai 패키지가 필요합니다: pip install openai")

        # API 키 확인
        api_key = getattr(settings, "OPENAI_API_KEY", "")
        if not api_key:
            raise CommandError("OPENAI_API_KEY가 설정되지 않았습니다")

        # 날짜 형식 검증
        if since:
            try:
                datetime.strptime(since, "%Y-%m-%d")
            except ValueError:
                raise CommandError("날짜 형식이 올바르지 않습니다 (YYYY-MM-DD)")

        # 대상 기사 조회
        from articles.models import Article

        queryset = Article.objects.filter(deleted_at__isnull=True)
        if not force:
            queryset = queryset.filter(embedding__isnull=True)
        if since:
            queryset = queryset.filter(write_date__gte=since)
        queryset = queryset.order_by("-write_date")[:batch_size]

        articles = list(queryset.values_list("id", "title", "content"))
        total = len(articles)

        self.stdout.write(f"임베딩 생성 대상: {total}건")

        if total == 0:
            self.stdout.write(self.style.SUCCESS("임베딩 생성 대상 기사가 없습니다"))
            return

        if dry_run:
            for article_id, title, _ in articles:
                self.stdout.write(f"  [DRY-RUN] id={article_id}: {title[:50]}")
            self.stdout.write(self.style.SUCCESS(f"[DRY-RUN] 대상 {total}건 확인 완료"))
            return

        # OpenAI 클라이언트 생성
        client = openai.OpenAI(api_key=api_key)

        stats = {"generated": 0, "saved": 0, "failed": 0}

        # 배치 단위로 처리
        chunk_size = min(self.MAX_BATCH_INPUT, batch_size)
        for i in range(0, total, chunk_size):
            chunk = articles[i:i + chunk_size]
            texts = [self._prepare_text(title, content) for _, title, content in chunk]

            try:
                embeddings = self._batch_generate(client, texts)

                for (article_id, title, _), embedding in zip(chunk, embeddings):
                    try:
                        Article.objects.filter(pk=article_id).update(embedding=embedding)
                        stats["saved"] += 1
                        stats["generated"] += 1
                        self.stdout.write(f"  임베딩 저장: id={article_id}, {title[:40]}")
                    except Exception as e:
                        stats["failed"] += 1
                        self.stderr.write(
                            self.style.ERROR(f"  저장 실패 id={article_id}: {e}")
                        )

                # Rate Limit 방지
                if i + chunk_size < total:
                    time.sleep(self.RATE_LIMIT_DELAY)

            except Exception as e:
                self.stderr.write(
                    self.style.ERROR(f"배치 임베딩 생성 실패 (offset={i}): {e}")
                )
                stats["failed"] += len(chunk)

        # 결과 출력
        self.stdout.write(f"\n{'=' * 50}")
        self.stdout.write("임베딩 생성 결과")
        self.stdout.write(f"{'=' * 50}")
        self.stdout.write(f"  전체 대상:  {total}건")
        self.stdout.write(f"  생성:       {stats['generated']}건")
        self.stdout.write(f"  저장:       {stats['saved']}건")
        self.stdout.write(f"  실패:       {stats['failed']}건")
        self.stdout.write(f"{'=' * 50}")

        if stats["failed"] == 0:
            self.stdout.write(self.style.SUCCESS("임베딩 생성 완료"))
        else:
            self.stdout.write(
                self.style.WARNING(f"임베딩 생성 완료 ({stats['failed']}건 실패)")
            )

    def _prepare_text(self, title: str, content: str) -> str:
        """임베딩 입력용 텍스트를 준비한다."""
        text = f"{title}\n{title}\n\n{content}"
        if len(text) > self.MAX_TEXT_LENGTH:
            text = text[:self.MAX_TEXT_LENGTH]
        return text.strip()

    def _batch_generate(
        self, client, texts: List[str]
    ) -> List[List[float]]:
        """OpenAI API로 배치 임베딩을 생성한다."""
        truncated = [t[:self.MAX_TEXT_LENGTH] for t in texts]

        for attempt in range(self.MAX_RETRIES):
            try:
                response = client.embeddings.create(
                    model=self.MODEL,
                    input=truncated,
                    dimensions=self.DIMENSIONS,
                )
                sorted_data = sorted(response.data, key=lambda d: d.index)
                return [d.embedding for d in sorted_data]

            except Exception as e:
                if attempt < self.MAX_RETRIES - 1:
                    wait_time = self.RETRY_DELAY * (2 ** attempt)
                    logger.warning(
                        "배치 임베딩 재시도 (%d/%d), %s초 대기: %s",
                        attempt + 1, self.MAX_RETRIES, wait_time, e,
                    )
                    time.sleep(wait_time)
                else:
                    raise
