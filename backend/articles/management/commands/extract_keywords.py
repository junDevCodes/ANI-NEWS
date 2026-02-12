"""
기사 키워드 추출 관리 커맨드

data-pipeline의 trending_keywords 모듈(KoNLPy Okt 하이브리드 토크나이저)을
재사용하여 기사 제목/본문에서 키워드를 추출하고 DB에 저장한다.

- KoNLPy 사용 가능 시: Okt 형태소 분석기로 명사/Alpha/Number 추출
- KoNLPy 불가 시: 정규식 기반 한국어 2글자+ / 영문 토큰 추출 (자동 fallback)

Usage:
    python manage.py extract_keywords                   # 키워드 없는 기사만
    python manage.py extract_keywords --all             # 전체 기사 재추출
    python manage.py extract_keywords --dry-run         # 변경 없이 미리보기
    python manage.py extract_keywords --max-keywords 10 # 기사당 최대 키워드 수
    python manage.py extract_keywords --tokenizer rule  # 정규식 전용
"""

import os
import re
import sys
from collections import Counter

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Count

from articles.models import Article, ArticleKeyword, Keyword

# 날짜/시간/숫자+단위 패턴 필터 (키워드로 부적합)
_NOISE_RE = re.compile(
    r"^\d{2,4}[-/.]\d{1,2}$"   # 2025-10, 10.11
    r"|^\d{1,2}:\d{2}$"         # 18:35
    r"|^\d+[일월년시분초]$"      # 16일, 10월
    r"|^\d+$"                    # 순수 숫자
)

# ============================================================
# data-pipeline 모듈 경로 추가
# ============================================================

# backend/ 디렉토리 → 상위가 프로젝트 루트
_BACKEND_DIR = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__)
    )))
)
_PROJECT_ROOT = os.path.dirname(_BACKEND_DIR)
_DATA_PIPELINE_BATCH = os.path.join(_PROJECT_ROOT, "data-pipeline", "batch")

if _DATA_PIPELINE_BATCH not in sys.path:
    sys.path.insert(0, _DATA_PIPELINE_BATCH)

# JAVA_HOME 자동 설정 (Windows, KoNLPy 의존)
_JAVA_HOME_CANDIDATES = [
    r"C:\Program Files\Eclipse Adoptium\jdk-21.0.5.11-hotspot",
    r"C:\Program Files\Java\jdk-21",
    r"C:\Program Files\Java\jdk-17",
]
for _p in _JAVA_HOME_CANDIDATES:
    if not os.environ.get("JAVA_HOME") and os.path.isdir(_p):
        os.environ["JAVA_HOME"] = _p
        break


class Command(BaseCommand):
    help = "data-pipeline의 KoNLPy 하이브리드 토크나이저로 기사 키워드를 추출합니다."

    def add_arguments(self, parser):
        parser.add_argument(
            "--all",
            action="store_true",
            help="이미 키워드가 있는 기사도 재추출 (기존 키워드 삭제 후 재생성)",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="DB 변경 없이 추출 결과만 출력",
        )
        parser.add_argument(
            "--max-keywords",
            type=int,
            default=10,
            help="기사당 최대 키워드 수 (기본: 10)",
        )
        parser.add_argument(
            "--tokenizer",
            choices=["auto", "konlpy", "rule"],
            default="auto",
            help="토크나이저 모드 (기본: auto — KoNLPy 우선, 실패 시 규칙 fallback)",
        )

    def handle(self, *args, **options):
        reprocess_all = options["all"]
        dry_run = options["dry_run"]
        max_keywords = options["max_keywords"]
        tokenizer_mode = options["tokenizer"]

        # trending_keywords 모듈 임포트
        try:
            import trending_keywords as tk
        except ImportError as e:
            self.stderr.write(
                self.style.ERROR(
                    f"trending_keywords 모듈 임포트 실패: {e}\n"
                    f"경로: {_DATA_PIPELINE_BATCH}"
                )
            )
            return

        # 토크나이저 초기화 테스트
        self.stdout.write(
            f"토크나이저 모드: {tokenizer_mode} "
            f"(KoNLPy 사용 가능: {'예' if tk.Okt is not None else '아니오'})"
        )

        # 대상 기사 조회
        queryset = Article.objects.filter(deleted_at__isnull=True)
        if not reprocess_all:
            articles_with_kw = (
                ArticleKeyword.objects.values_list("article_id", flat=True)
                .distinct()
            )
            queryset = queryset.exclude(id__in=articles_with_kw)

        articles = list(queryset.order_by("id"))
        total = len(articles)

        if total == 0:
            self.stdout.write(self.style.SUCCESS("추출할 기사가 없습니다."))
            return

        self.stdout.write(f"대상 기사: {total}개 (max_keywords={max_keywords})")

        created_keywords = 0
        created_links = 0

        for idx, article in enumerate(articles, 1):
            extracted = self._extract_article_keywords(
                tk, article, max_keywords, tokenizer_mode,
            )

            if dry_run:
                self.stdout.write(
                    f"[{idx}/{total}] {article.title[:50]}... "
                    f"-> {', '.join(extracted)}"
                )
                continue

            with transaction.atomic():
                if reprocess_all:
                    ArticleKeyword.objects.filter(article=article).delete()

                for kw_name in extracted:
                    keyword_obj, kw_created = Keyword.objects.get_or_create(
                        name=kw_name,
                    )
                    if kw_created:
                        created_keywords += 1

                    _, link_created = ArticleKeyword.objects.get_or_create(
                        article=article,
                        keyword=keyword_obj,
                    )
                    if link_created:
                        created_links += 1

            if idx % 20 == 0 or idx == total:
                self.stdout.write(f"  진행: {idx}/{total}")

        if dry_run:
            self.stdout.write(self.style.WARNING("dry-run 모드: DB 변경 없음"))
        else:
            self._recalculate_keyword_counts()
            self.stdout.write(
                self.style.SUCCESS(
                    f"완료! 신규 키워드 {created_keywords}개, "
                    f"기사-키워드 연결 {created_links}개 생성"
                )
            )

    def _extract_article_keywords(
        self, tk, article: Article, max_keywords: int, tokenizer_mode: str,
    ) -> list:
        """data-pipeline의 하이브리드 토크나이저를 사용하여 기사 키워드를 추출한다.

        1. 제목 토큰 추출 (가중치 3배)
        2. 본문 앞 1500자 토큰 추출 (가중치 1배)
        3. 정규화 + 유효성 검증
        4. 빈도 가중 상위 N개 반환
        """
        title = article.title or ""
        content = (article.content or "")[:1500]

        # 제목 전처리 (동의어 치환)
        clean_title = tk._pre_normalize_title_text(title)

        # 토큰 추출 (KoNLPy Okt 또는 규칙 기반)
        title_tokens = tk._extract_title_tokens(clean_title, tokenizer_mode)
        content_tokens = tk._extract_title_tokens(content, tokenizer_mode)

        # 가중 빈도 계산 (제목 ×3, 본문 ×1)
        counter = Counter()
        for token in title_tokens:
            normalized = tk._normalize_token(token)
            if tk._is_valid_token(normalized) and not _NOISE_RE.match(normalized):
                counter[normalized] += 3
        for token in content_tokens:
            normalized = tk._normalize_token(token)
            if tk._is_valid_token(normalized) and not _NOISE_RE.match(normalized):
                counter[normalized] += 1

        ranked = counter.most_common(max_keywords)
        return [kw for kw, _ in ranked]

    def _recalculate_keyword_counts(self):
        """모든 키워드의 사용 횟수를 ArticleKeyword 기준으로 재계산한다."""
        keywords = Keyword.objects.annotate(
            real_count=Count("article_keywords")
        )
        updated = 0
        for kw in keywords:
            if kw.count != kw.real_count:
                Keyword.objects.filter(id=kw.id).update(count=kw.real_count)
                updated += 1
        if updated:
            self.stdout.write(f"  키워드 사용 횟수 {updated}건 보정 완료")
