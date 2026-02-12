"""PostgreSQL ↔ Elasticsearch 동기화 커맨드

PostgreSQL의 기사 데이터를 Elasticsearch에 동기화한다.
ES helpers.bulk API를 사용한 배치 인덱싱으로 성능을 최적화한다.

사용법:
    python manage.py sync_elasticsearch --full                # 전체 재동기화
    python manage.py sync_elasticsearch --since 2026-02-01    # 특정 날짜 이후
    python manage.py sync_elasticsearch --batch-size 200      # 배치 크기 조정
    python manage.py sync_elasticsearch --delete-orphans      # ES에만 있는 문서 삭제
"""

import logging
import time
from datetime import datetime

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

try:
    from elasticsearch.helpers import bulk, scan
except ImportError:
    bulk = None
    scan = None

logger = logging.getLogger("common")


def _get_es_client():
    """Elasticsearch 클라이언트를 생성한다."""
    try:
        from elasticsearch import Elasticsearch
    except ImportError:
        raise CommandError(
            "elasticsearch 패키지가 필요합니다: pip install elasticsearch"
        )

    es_url = getattr(settings, "ES_URL", None)
    if not es_url:
        raise CommandError("ES_URL 설정이 없습니다. settings를 확인하세요.")

    es = Elasticsearch(es_url, request_timeout=30)
    if not es.ping():
        raise CommandError(f"Elasticsearch 연결 실패: {es_url}")

    return es


def _get_index_name():
    """ES 인덱스 이름을 반환한다."""
    return getattr(settings, "ES_INDEX_NAME", "news")


class Command(BaseCommand):
    help = "PostgreSQL의 기사 데이터를 Elasticsearch에 동기화한다"

    def add_arguments(self, parser):
        parser.add_argument(
            "--full",
            action="store_true",
            help="전체 기사를 재동기화한다",
        )
        parser.add_argument(
            "--since",
            type=str,
            default=None,
            help="특정 날짜(YYYY-MM-DD) 이후 생성/수정된 기사만 동기화",
        )
        parser.add_argument(
            "--batch-size",
            type=int,
            default=100,
            help="배치 인덱싱 크기 (기본: 100)",
        )
        parser.add_argument(
            "--delete-orphans",
            action="store_true",
            help="PostgreSQL에 없는 ES 문서를 삭제한다",
        )
        parser.add_argument(
            "--index",
            type=str,
            default=None,
            help="대상 인덱스 이름 (기본: settings.ES_INDEX_NAME)",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="실제 인덱싱 없이 대상 건수만 확인",
        )

    def handle(self, *args, **options):
        full = options["full"]
        since = options["since"]
        batch_size = options["batch_size"]
        delete_orphans = options["delete_orphans"]
        dry_run = options["dry_run"]

        # --full 또는 --since 중 하나는 필수
        if not full and not since and not delete_orphans:
            self.stderr.write(
                self.style.ERROR(
                    "--full, --since, 또는 --delete-orphans 옵션 중 하나를 지정하세요.\n"
                    "예: python manage.py sync_elasticsearch --full"
                )
            )
            return

        # --since 날짜 파싱
        since_date = None
        if since:
            try:
                since_date = datetime.strptime(since, "%Y-%m-%d")
                since_date = timezone.make_aware(since_date)
            except ValueError:
                self.stderr.write(
                    self.style.ERROR(
                        f"날짜 형식 오류: {since} (올바른 형식: YYYY-MM-DD)"
                    )
                )
                return

        # ES 클라이언트 + 인덱스 확인
        es = _get_es_client()
        index_name = options["index"] or _get_index_name()

        if not es.indices.exists(index=index_name):
            self.stderr.write(
                self.style.ERROR(
                    f"인덱스 '{index_name}'가 존재하지 않습니다.\n"
                    "먼저 'python manage.py es_index create'를 실행하세요."
                )
            )
            return

        self.stdout.write(f"대상 인덱스: {index_name}")

        # 동기화 실행
        start_time = time.time()

        if delete_orphans:
            self._delete_orphans(es, index_name, dry_run)

        if full or since_date:
            self._sync_articles(es, index_name, since_date, batch_size, dry_run)

        elapsed = time.time() - start_time
        self.stdout.write(
            self.style.SUCCESS(f"\n동기화 완료 (소요 시간: {elapsed:.1f}초)")
        )

    def _sync_articles(self, es, index_name, since_date, batch_size, dry_run):
        """기사를 ES에 동기화한다."""
        from articles.models import Article

        # 대상 기사 조회
        queryset = Article.objects.filter(
            deleted_at__isnull=True
        ).select_related("category", "source").prefetch_related(
            "article_keywords__keyword"
        )

        if since_date:
            queryset = queryset.filter(updated_at__gte=since_date)
            self.stdout.write(f"증분 동기화: {since_date.strftime('%Y-%m-%d')} 이후")
        else:
            self.stdout.write("전체 동기화 모드")

        total_count = queryset.count()
        self.stdout.write(f"동기화 대상: {total_count:,}건")

        if total_count == 0:
            self.stdout.write(self.style.WARNING("동기화할 기사가 없습니다."))
            return

        if dry_run:
            self.stdout.write(
                self.style.WARNING(f"[DRY-RUN] {total_count:,}건 동기화 예정 (실행 안 함)")
            )
            return

        # 배치 인덱싱
        success_count = 0
        fail_count = 0
        batch_num = 0

        # queryset을 batch_size 단위로 순회
        article_ids = list(queryset.values_list("id", flat=True))

        for i in range(0, len(article_ids), batch_size):
            batch_ids = article_ids[i : i + batch_size]
            batch_articles = Article.objects.filter(
                id__in=batch_ids
            ).select_related("category", "source").prefetch_related(
                "article_keywords__keyword"
            )

            actions = []
            for article in batch_articles:
                doc = self._article_to_es_doc(article)
                actions.append(
                    {
                        "_index": index_name,
                        "_id": str(article.id),
                        "_source": doc,
                    }
                )

            # bulk 인덱싱
            try:
                ok, errors = bulk(
                    es,
                    actions,
                    raise_on_error=False,
                    raise_on_exception=False,
                )
                success_count += ok

                if errors:
                    for err in errors:
                        fail_count += 1
                        logger.error("ES 인덱싱 실패: %s", err)

            except Exception as e:
                fail_count += len(actions)
                logger.error("배치 인덱싱 실패: %s", e)

            batch_num += 1
            processed = min(i + batch_size, len(article_ids))
            progress = processed / len(article_ids) * 100
            self.stdout.write(
                f"  진행: {processed:,}/{total_count:,} "
                f"({progress:.1f}%) — "
                f"성공: {success_count:,}, 실패: {fail_count:,}",
                ending="\r",
            )

        self.stdout.write("")  # 줄바꿈

        # 결과 요약
        self.stdout.write(f"\n{'=' * 50}")
        self.stdout.write("동기화 결과")
        self.stdout.write(f"{'=' * 50}")
        self.stdout.write(f"  대상:      {total_count:,}건")
        self.stdout.write(
            self.style.SUCCESS(f"  성공:      {success_count:,}건")
        )
        if fail_count > 0:
            self.stdout.write(
                self.style.ERROR(f"  실패:      {fail_count:,}건")
            )
        self.stdout.write(f"  배치 수:   {batch_num}회 (크기: {batch_size})")
        self.stdout.write(f"{'=' * 50}")

    def _article_to_es_doc(self, article) -> dict:
        """Article 모델 인스턴스를 ES 문서 dict로 변환한다."""
        # 키워드 추출
        keywords = []
        try:
            keywords = [
                ak.keyword.name
                for ak in article.article_keywords.all()
            ]
        except Exception:
            pass

        embedding = None
        try:
            if article.embedding is not None:
                embedding = [float(v) for v in list(article.embedding)]
        except Exception:
            embedding = None

        doc = {
            "id": article.id,
            "title": article.title,
            "summary": article.summary or "",
            "content": article.content or "",
            "writer": article.writer or "",
            "write_date": (
                article.write_date.isoformat() if article.write_date else None
            ),
            "category_id": article.category_id,
            "category_code": (
                article.category.code if article.category else ""
            ),
            "category_name": (
                article.category.code if article.category else ""
            ),
            "category_label": (
                article.category.name if article.category else ""
            ),
            "source_id": article.source_id,
            "source_name": (
                article.source.name if article.source else ""
            ),
            "keywords": keywords,
            "url": article.url,
            "image_url": article.image_url or "",
            "view_count": article.view_count,
            "like_count": article.like_count,
            "created_at": (
                article.created_at.isoformat() if article.created_at else None
            ),
        }

        if embedding is not None:
            doc["embedding"] = embedding

        return doc

    def _delete_orphans(self, es, index_name, dry_run):
        """PostgreSQL에 없는 ES 문서를 삭제한다."""
        from articles.models import Article

        self.stdout.write("고아 문서 검색 중...")

        # DB에서 유효한 기사 ID 조회
        db_ids = set(
            Article.objects.filter(
                deleted_at__isnull=True
            ).values_list("id", flat=True)
        )
        self.stdout.write(f"  PostgreSQL 기사: {len(db_ids):,}건")

        # ES에서 모든 문서 ID 조회
        orphan_es_ids = []
        es_total = 0

        try:
            for hit in scan(
                es,
                index=index_name,
                query={"query": {"match_all": {}}},
                _source=["id"],
                scroll="2m",
            ):
                es_total += 1
                source_id = hit["_source"].get("id")
                if source_id and source_id not in db_ids:
                    orphan_es_ids.append(hit["_id"])
        except Exception as e:
            self.stderr.write(
                self.style.ERROR(f"ES 문서 스캔 실패: {e}")
            )
            return

        self.stdout.write(f"  Elasticsearch 문서: {es_total:,}건")
        self.stdout.write(f"  고아 문서: {len(orphan_es_ids):,}건")

        if not orphan_es_ids:
            self.stdout.write(self.style.SUCCESS("삭제할 고아 문서가 없습니다."))
            return

        if dry_run:
            self.stdout.write(
                self.style.WARNING(
                    f"[DRY-RUN] {len(orphan_es_ids):,}건 삭제 예정 (실행 안 함)"
                )
            )
            return

        # 고아 문서 삭제
        deleted = 0
        failed = 0

        for es_id in orphan_es_ids:
            try:
                es.delete(index=index_name, id=es_id)
                deleted += 1
            except Exception as e:
                failed += 1
                logger.error("ES 문서 삭제 실패 (ID: %s): %s", es_id, e)

        self.stdout.write(
            self.style.SUCCESS(f"고아 문서 삭제 완료: {deleted:,}건 삭제, {failed:,}건 실패")
        )
