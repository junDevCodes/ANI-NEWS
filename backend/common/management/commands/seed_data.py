"""시드 데이터 일괄 로드 커맨드

사용법:
    python manage.py seed_data           # 전체 fixture 로드
    python manage.py seed_data --reset   # 기존 데이터 삭제 후 재로드
    python manage.py seed_data --only categories sources  # 특정 fixture만 로드
"""

import os

from django.core.management import call_command
from django.core.management.base import BaseCommand

# 로드 순서 (FK 의존성 고려)
FIXTURE_ORDER = [
    "categories",
    "sources",
    "market_indices",
    "sample_stocks",
    "sample_articles",
    "sample_keywords",
    "sample_article_keywords",
]


class Command(BaseCommand):
    help = "시드 데이터를 일괄 로드한다 (fixtures/ 디렉토리의 JSON 파일)"

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="기존 시드 데이터를 삭제하고 재로드한다",
        )
        parser.add_argument(
            "--only",
            nargs="+",
            type=str,
            choices=FIXTURE_ORDER,
            help="특정 fixture만 로드한다",
        )

    def handle(self, *args, **options):
        fixtures_dir = os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))),
            "fixtures",
        )

        targets = options["only"] or FIXTURE_ORDER

        if options["reset"]:
            self._reset_data(targets)

        loaded = 0
        skipped = 0

        for name in FIXTURE_ORDER:
            if name not in targets:
                continue

            fixture_path = os.path.join(fixtures_dir, f"{name}.json")
            if not os.path.exists(fixture_path):
                self.stdout.write(
                    self.style.WARNING(f"  [{name}] 파일 없음: {fixture_path}")
                )
                skipped += 1
                continue

            try:
                call_command("loaddata", fixture_path, verbosity=0)
                self.stdout.write(
                    self.style.SUCCESS(f"  [{name}] 로드 완료")
                )
                loaded += 1
            except Exception as e:
                self.stdout.write(
                    self.style.ERROR(f"  [{name}] 로드 실패: {e}")
                )
                skipped += 1

        self.stdout.write("")
        self.stdout.write(
            self.style.SUCCESS(
                f"시드 데이터 로드 완료: 성공 {loaded}건, 실패/건너뜀 {skipped}건"
            )
        )

    def _reset_data(self, targets):
        """시드 데이터 관련 테이블의 기존 데이터를 삭제한다."""
        self.stdout.write(self.style.WARNING("기존 시드 데이터 초기화 중..."))

        # FK 의존성 역순으로 삭제
        model_map = {
            "sample_article_keywords": ("articles", "ArticleKeyword"),
            "sample_articles": ("articles", "Article"),
            "sample_keywords": ("articles", "Keyword"),
            "sample_stocks": ("market", "Stock"),
            "market_indices": ("market", "MarketIndex"),
            "sources": ("articles", "Source"),
            "categories": ("articles", "Category"),
        }

        from django.apps import apps

        for name in reversed(FIXTURE_ORDER):
            if name not in targets or name not in model_map:
                continue
            app_label, model_name = model_map[name]
            try:
                model = apps.get_model(app_label, model_name)
                count = model.objects.count()
                if count > 0:
                    model.objects.all().delete()
                    self.stdout.write(f"  [{name}] {count}건 삭제")
            except Exception as e:
                self.stdout.write(
                    self.style.WARNING(f"  [{name}] 삭제 실패: {e}")
                )

        self.stdout.write(self.style.SUCCESS("  초기화 완료"))
        self.stdout.write("")
