"""Generate pgvector embeddings through a GMS OpenAI-compatible endpoint."""

import logging
import time
from datetime import datetime
from typing import List, Sequence, Tuple

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

logger = logging.getLogger("common")

try:
    import openai
except ImportError:
    openai = None  # type: ignore


class Command(BaseCommand):
    help = "임베딩이 없는 기사에 대해 GMS(OpenAI-compatible) 임베딩을 생성해 저장합니다."

    DEFAULT_MODEL = "text-embedding-3-small"
    DEFAULT_DIMENSIONS = 1536
    MAX_TEXT_LENGTH = 8000
    MAX_BATCH_INPUT = 100
    SAFE_API_BATCH_INPUT = 5
    MAX_RETRIES = 3
    RETRY_DELAY = 2.0
    RATE_LIMIT_DELAY = 0.1

    def add_arguments(self, parser):
        parser.add_argument(
            "--batch-size",
            type=int,
            default=50,
            help="한 라운드에서 처리할 기사 수 (기본: 50)",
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
            help="이미 임베딩이 있는 기사도 재생성",
        )
        parser.add_argument(
            "--until-empty",
            action="store_true",
            help="미임베딩 기사가 0건이 될 때까지 라운드를 반복",
        )
        parser.add_argument(
            "--max-rounds",
            type=int,
            default=0,
            help="until-empty 모드 최대 라운드 수 (0이면 무제한)",
        )

    def handle(self, *args, **options):
        batch_size = options["batch_size"]
        since = options["since"]
        dry_run = options["dry_run"]
        force = options["force"]
        until_empty = options["until_empty"]
        max_rounds = options["max_rounds"]

        if batch_size <= 0:
            raise CommandError("--batch-size는 1 이상이어야 합니다.")
        if max_rounds < 0:
            raise CommandError("--max-rounds는 0 이상이어야 합니다.")
        if until_empty and force:
            raise CommandError("--until-empty와 --force는 함께 사용할 수 없습니다.")

        if openai is None:
            raise CommandError("openai 패키지가 필요합니다. pip install openai")

        gms_key = getattr(settings, "GMS_KEY", "")
        if not gms_key:
            raise CommandError("GMS_KEY가 설정되지 않았습니다.")

        gms_base_url = getattr(
            settings,
            "GMS_OPENAI_BASE_URL",
            "https://gms.ssafy.io/gmsapi/api.openai.com/v1",
        )
        model = getattr(settings, "GMS_EMBEDDING_MODEL", self.DEFAULT_MODEL)
        dimensions = int(getattr(settings, "GMS_EMBEDDING_DIMENSIONS", self.DEFAULT_DIMENSIONS))

        if since:
            try:
                datetime.strptime(since, "%Y-%m-%d")
            except ValueError as exc:
                raise CommandError("날짜 형식이 올바르지 않습니다 (YYYY-MM-DD)") from exc

        from articles.models import Article

        if dry_run:
            articles = self._fetch_articles(Article, batch_size, since, force)
            total = len(articles)
            self.stdout.write(f"임베딩 생성 대상: {total}건")
            if total == 0:
                self.stdout.write(self.style.SUCCESS("임베딩 생성 대상 기사가 없습니다"))
                return
            for article_id, title, _ in articles:
                self.stdout.write(f"  [DRY-RUN] id={article_id}: {title[:50]}")
            if until_empty:
                self.stdout.write(
                    self.style.WARNING(
                        "[DRY-RUN] until-empty 모드는 실제 저장 실행에서만 전체 소진됩니다."
                    )
                )
            self.stdout.write(self.style.SUCCESS(f"[DRY-RUN] 대상 {total}건 확인 완료"))
            return

        client = openai.OpenAI(api_key=gms_key, base_url=gms_base_url)
        stats = {"total_target": 0, "generated": 0, "saved": 0, "failed": 0, "rounds": 0}

        while True:
            if max_rounds > 0 and stats["rounds"] >= max_rounds:
                self.stdout.write(
                    self.style.WARNING(
                        f"최대 라운드({max_rounds}) 도달로 실행을 종료합니다."
                    )
                )
                break

            articles = self._fetch_articles(Article, batch_size, since, force)
            round_target = len(articles)

            if round_target == 0:
                if stats["rounds"] == 0:
                    self.stdout.write("임베딩 생성 대상: 0건")
                    self.stdout.write(self.style.SUCCESS("임베딩 생성 대상 기사가 없습니다"))
                else:
                    self.stdout.write(
                        self.style.SUCCESS(
                            f"미임베딩 기사 0건 확인, 라운드 {stats['rounds']}회 후 종료"
                        )
                    )
                break

            stats["rounds"] += 1
            stats["total_target"] += round_target
            self.stdout.write(
                f"[ROUND {stats['rounds']}] 임베딩 생성 대상: {round_target}건 "
                f"(누적 대상 {stats['total_target']}건)"
            )

            chunk_size = max(1, min(self.MAX_BATCH_INPUT, self.SAFE_API_BATCH_INPUT, batch_size))
            for i in range(0, round_target, chunk_size):
                chunk = articles[i : i + chunk_size]
                texts = [self._prepare_text(title, content) for _, title, content in chunk]
                self._process_chunk(
                    article_model=Article,
                    client=client,
                    chunk=chunk,
                    texts=texts,
                    model=model,
                    dimensions=dimensions,
                    stats=stats,
                    offset=i,
                )
                if i + chunk_size < round_target:
                    time.sleep(self.RATE_LIMIT_DELAY)

            if not until_empty:
                break

        self.stdout.write(f"\n{'=' * 50}")
        self.stdout.write("임베딩 생성 결과")
        self.stdout.write(f"{'=' * 50}")
        self.stdout.write(f"  라운드 수:   {stats['rounds']}")
        self.stdout.write(f"  누적 대상:   {stats['total_target']}건")
        self.stdout.write(f"  생성:       {stats['generated']}건")
        self.stdout.write(f"  저장:       {stats['saved']}건")
        self.stdout.write(f"  실패:       {stats['failed']}건")
        self.stdout.write(f"{'=' * 50}")

        if stats["failed"] == 0:
            self.stdout.write(self.style.SUCCESS("임베딩 생성 완료"))
        else:
            self.stdout.write(self.style.WARNING(f"임베딩 생성 완료 ({stats['failed']}건 실패)"))

    def _fetch_articles(self, article_model, batch_size: int, since: str | None, force: bool):
        queryset = article_model.objects.filter(deleted_at__isnull=True)
        if not force:
            queryset = queryset.filter(embedding__isnull=True)
        if since:
            queryset = queryset.filter(write_date__gte=since)
        queryset = queryset.order_by("-write_date")[:batch_size]
        return list(queryset.values_list("id", "title", "content"))

    def _prepare_text(self, title: str, content: str) -> str:
        text = f"{title}\n{title}\n\n{content}"
        if len(text) > self.MAX_TEXT_LENGTH:
            text = text[: self.MAX_TEXT_LENGTH]
        return text.strip()

    def _save_embedding(self, article_model, article_id: int, title: str, embedding: List[float], stats: dict):
        try:
            article_model.objects.filter(pk=article_id).update(embedding=embedding)
            stats["saved"] += 1
            stats["generated"] += 1
            self.stdout.write(f"  임베딩 저장 id={article_id}, {title[:40]}")
        except Exception as exc:
            stats["failed"] += 1
            self.stderr.write(self.style.ERROR(f"  저장 실패 id={article_id}: {exc}"))

    def _process_chunk(
        self,
        *,
        article_model,
        client,
        chunk: Sequence[Tuple[int, str, str]],
        texts: Sequence[str],
        model: str,
        dimensions: int,
        stats: dict,
        offset: int,
    ):
        try:
            embeddings = self._batch_generate(client, list(texts), model=model, dimensions=dimensions)
        except Exception as exc:
            self.stderr.write(
                self.style.ERROR(
                    f"배치 임베딩 생성 실패 (offset={offset}): {exc} -> 단건 폴백"
                )
            )
            embeddings = []

        if len(embeddings) == len(chunk):
            for (article_id, title, _), embedding in zip(chunk, embeddings):
                self._save_embedding(article_model, article_id, title, embedding, stats)
            return

        if embeddings:
            for (article_id, title, _), embedding in zip(chunk, embeddings):
                self._save_embedding(article_model, article_id, title, embedding, stats)
            self.stderr.write(
                self.style.WARNING(
                    f"배치 응답 누락 감지 (offset={offset}): {len(chunk) - len(embeddings)}건 단건 폴백"
                )
            )

        for article_id, title, content in chunk[len(embeddings) :]:
            text = self._prepare_text(title, content)
            try:
                embedding = self._batch_generate(
                    client,
                    [text],
                    model=model,
                    dimensions=dimensions,
                )[0]
                self._save_embedding(article_model, article_id, title, embedding, stats)
            except Exception as exc:
                stats["failed"] += 1
                self.stderr.write(self.style.ERROR(f"  단건 임베딩 실패 id={article_id}: {exc}"))

    def _batch_generate(
        self,
        client,
        texts: List[str],
        *,
        model: str,
        dimensions: int,
    ) -> List[List[float]]:
        truncated = [t[: self.MAX_TEXT_LENGTH] for t in texts]

        for attempt in range(self.MAX_RETRIES):
            try:
                response = client.embeddings.create(
                    model=model,
                    input=truncated,
                    dimensions=dimensions,
                )
                sorted_data = sorted(response.data, key=lambda d: d.index)
                return [d.embedding for d in sorted_data]
            except Exception as exc:
                if attempt < self.MAX_RETRIES - 1:
                    wait_time = self.RETRY_DELAY * (2**attempt)
                    logger.warning(
                        "배치 임베딩 재시도 (%d/%d), %.1f초 대기: %s",
                        attempt + 1,
                        self.MAX_RETRIES,
                        wait_time,
                        exc,
                    )
                    time.sleep(wait_time)
                else:
                    raise
