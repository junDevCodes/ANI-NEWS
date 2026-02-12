"""CSV 데이터셋을 PostgreSQL에 직접 적재하는 관리 커맨드.

Kafka 없이 파이프(|) 구분 CSV 파일의 뉴스 기사를 Django ORM으로 DB에 저장한다.
적재 후 generate_embeddings, sync_elasticsearch와 함께 사용한다.

사용법:
    python manage.py load_csv dataset/test_100.csv
    python manage.py load_csv dataset/test_100.csv --dry-run
    python manage.py load_csv dataset/test_100.csv --limit 10
"""

import logging
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

logger = logging.getLogger("common")

# 한국어 카테고리 → 영어 코드 매핑 (category_mapping.py 동일)
CATEGORY_ALIASES = {
    "IT·과학": "IT_science",
    "IT/과학": "IT_science",
    "IT_과학": "IT_science",
    "경제": "economy",
    "증권": "economy",
    "사회": "society",
    "사회일반": "society",
    "정치": "politics",
    "국제": "world",
    "생활문화": "lifestyle",
    "라이프스타일": "lifestyle",
    "문화": "culture",
    "스포츠": "sports",
    "연예": "entertainment",
    "산업": "industry",
    "건강": "health",
    "교육": "education",
    "사건사고": "incident",
    "여성복지": "welfare",
    "여행레저": "travel_leisure",
    "지역": "local",
    "취미": "hobby",
}


class Command(BaseCommand):
    help = "파이프(|) 구분 CSV 파일의 뉴스 기사를 DB에 적재한다"

    def add_arguments(self, parser):
        parser.add_argument("csv_file", type=str, help="적재할 CSV 파일 경로")
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="실제 저장 없이 파싱 결과만 출력",
        )
        parser.add_argument(
            "--limit",
            type=int,
            default=0,
            help="최대 적재 건수 (0=무제한)",
        )

    def handle(self, *args, **options):
        csv_path = Path(options["csv_file"])
        dry_run = options["dry_run"]
        limit = options["limit"]

        if not csv_path.exists():
            raise CommandError(f"파일을 찾을 수 없습니다: {csv_path}")

        try:
            import pandas as pd
        except ImportError:
            raise CommandError("pandas 패키지가 필요합니다: pip install pandas")

        self.stdout.write(f"CSV 파일 로딩: {csv_path}")

        # CSV 파싱 (pipe 구분자)
        df = pd.read_csv(
            csv_path,
            sep="|",
            quotechar='"',
            on_bad_lines="skip",
            encoding="utf-8",
        )
        df = df.fillna("")

        total = len(df)
        if limit > 0:
            df = df.head(limit)
            self.stdout.write(f"적재 제한: {limit}건 / 전체 {total}건")

        target = len(df)
        self.stdout.write(f"적재 대상: {target}건")

        if dry_run:
            for idx, row in df.iterrows():
                title = str(row.get("title", "")).strip()[:50]
                cat = str(row.get("category", "")).strip()
                code = CATEGORY_ALIASES.get(cat, cat)
                self.stdout.write(f"  [DRY-RUN] [{code}] {title}")
            self.stdout.write(
                self.style.WARNING(f"[DRY-RUN] {target}건 적재 예정 (실행 안 함)")
            )
            return

        from articles.models import Article, Category, Source

        stats = {"saved": 0, "skipped": 0, "failed": 0}

        for idx, row in df.iterrows():
            try:
                title = str(row.get("title", "")).strip()
                if not title:
                    stats["skipped"] += 1
                    continue

                link = str(row.get("link", "")).strip()
                if not link:
                    stats["skipped"] += 1
                    continue

                # 중복 URL 검사
                if Article.objects.filter(url=link).exists():
                    stats["skipped"] += 1
                    continue

                # 카테고리 매핑
                raw_category = str(row.get("category", "")).strip()
                category_code = CATEGORY_ALIASES.get(raw_category, raw_category)
                category = None
                if category_code:
                    category = Category.objects.filter(code=category_code).first()
                    if not category:
                        # alias로 한 번 더 시도
                        category = Category.objects.filter(name=raw_category).first()

                # 소스 조회/생성
                source_name = str(row.get("company", "")).strip()
                source = None
                if source_name:
                    domain = urlparse(link).netloc if link else ""
                    source, _ = Source.objects.get_or_create(
                        name=source_name,
                        defaults={"domain": domain},
                    )

                # 날짜 파싱
                write_date = timezone.now()
                published = str(row.get("published", "")).strip()
                if published:
                    try:
                        parsed = datetime.fromisoformat(
                            published.replace(" ", "T")
                        )
                        if timezone.is_naive(parsed):
                            write_date = timezone.make_aware(parsed)
                        else:
                            write_date = parsed
                    except (ValueError, TypeError):
                        pass

                # 기사 본문
                content = str(row.get("article", "")).strip()
                summary = content[:500] if content else ""

                # 기사 저장
                Article.objects.create(
                    title=title[:300],
                    summary=summary,
                    content=content,
                    url=link[:500],
                    writer=str(row.get("reporter", "")).strip()[:255],
                    write_date=write_date,
                    category=category,
                    source=source,
                    image_url="",
                )
                stats["saved"] += 1

                if stats["saved"] % 10 == 0:
                    self.stdout.write(
                        f"  진행: {stats['saved']}/{target}건 저장 완료"
                    )

            except Exception as e:
                stats["failed"] += 1
                logger.error(
                    "CSV 적재 실패 (행 %d): %s — %s",
                    idx,
                    str(row.get("title", ""))[:30],
                    e,
                )

        # 결과 출력
        self.stdout.write(f"\n{'=' * 50}")
        self.stdout.write("CSV 적재 결과")
        self.stdout.write(f"{'=' * 50}")
        self.stdout.write(f"  대상:     {target}건")
        self.stdout.write(self.style.SUCCESS(f"  저장:     {stats['saved']}건"))
        self.stdout.write(f"  스킵:     {stats['skipped']}건")
        if stats["failed"] > 0:
            self.stdout.write(
                self.style.ERROR(f"  실패:     {stats['failed']}건")
            )
        self.stdout.write(f"{'=' * 50}")

        if stats["saved"] > 0:
            self.stdout.write(
                "\n다음 단계:"
                "\n  1. python manage.py generate_embeddings --until-empty"
                "\n  2. python manage.py sync_elasticsearch --full"
            )
