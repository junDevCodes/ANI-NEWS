"""페이지네이션 유틸리티 단위 테스트"""

from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from articles.factories import ArticleFactory, CategoryFactory, SourceFactory
from articles.models import Article
from common.pagination import CursorPagination, OffsetPagination


class CursorEncodingTest(TestCase):
    """CursorPagination 인코딩/디코딩 검증"""

    def test_커서_인코딩_디코딩_라운드트립(self):
        """인코딩한 커서를 디코딩하면 원본 데이터를 복원한다"""
        now = timezone.now()
        cursor = CursorPagination.encode_cursor(42, now)
        decoded = CursorPagination.decode_cursor(cursor)

        self.assertEqual(decoded["id"], 42)
        self.assertEqual(decoded["created_at"], now.isoformat())

    def test_빈_커서_디코딩_시_None(self):
        """빈 문자열 커서 디코딩 시 None을 반환한다"""
        result = CursorPagination.decode_cursor("")
        self.assertIsNone(result)

    def test_None_커서_디코딩_시_None(self):
        """None 커서 디코딩 시 None을 반환한다"""
        result = CursorPagination.decode_cursor(None)
        self.assertIsNone(result)

    def test_잘못된_Base64_커서_디코딩_시_ValueError(self):
        """잘못된 Base64 문자열은 ValueError를 발생시킨다"""
        with self.assertRaises(ValueError):
            CursorPagination.decode_cursor("not-valid-base64!!!")

    def test_필수_필드_누락_시_ValueError(self):
        """id 또는 created_at이 없으면 ValueError를 발생시킨다"""
        import base64
        import json

        invalid = base64.b64encode(json.dumps({"id": 1}).encode()).decode()
        with self.assertRaises(ValueError):
            CursorPagination.decode_cursor(invalid)


class CursorPaginationTest(TestCase):
    """CursorPagination.paginate_queryset 검증"""

    @classmethod
    def setUpTestData(cls):
        """테스트용 기사 30건 생성"""
        cat = CategoryFactory(code="test_cursor", name="테스트")
        src = SourceFactory(name="커서테스트소스", domain="cursor.test.com")
        base_time = timezone.now() - timedelta(hours=30)
        cls.articles = []
        for i in range(30):
            article = ArticleFactory(
                category=cat,
                source=src,
                title=f"커서테스트 기사 {i}",
                url=f"https://cursor.test.com/{i}",
            )
            # created_at을 수동으로 업데이트하여 순서 보장
            Article.objects.filter(pk=article.pk).update(
                created_at=base_time + timedelta(hours=i)
            )
            article.refresh_from_db()
            cls.articles.append(article)

    def test_첫_페이지_조회(self):
        """커서 없이 조회하면 최신순으로 첫 페이지를 반환한다"""
        paginator = CursorPagination()
        qs = Article.objects.filter(title__startswith="커서테스트")
        results, info = paginator.paginate_queryset(qs, limit=10)

        self.assertEqual(len(results), 10)
        self.assertEqual(info["type"], "cursor")
        self.assertTrue(info["has_next"])
        self.assertFalse(info["has_prev"])
        self.assertEqual(info["total_count"], 30)
        self.assertEqual(info["page_size"], 10)

    def test_두번째_페이지_조회(self):
        """커서를 전달하면 해당 위치 이후 데이터를 반환한다"""
        paginator = CursorPagination()
        qs = Article.objects.filter(title__startswith="커서테스트")

        # 1페이지
        results1, info1 = paginator.paginate_queryset(qs, limit=10)
        next_cursor = info1["next_cursor"]

        # 2페이지
        results2, info2 = paginator.paginate_queryset(qs, cursor=next_cursor, limit=10)
        self.assertEqual(len(results2), 10)
        self.assertTrue(info2["has_prev"])
        self.assertTrue(info2["has_next"])

        # 1페이지와 2페이지는 겹치지 않아야 함
        ids1 = {r.id for r in results1}
        ids2 = {r.id for r in results2}
        self.assertEqual(len(ids1 & ids2), 0)

    def test_limit_기본값_20(self):
        """limit 미지정 시 기본값 20으로 조회한다"""
        paginator = CursorPagination()
        qs = Article.objects.filter(title__startswith="커서테스트")
        results, info = paginator.paginate_queryset(qs)
        self.assertEqual(info["page_size"], 20)

    def test_limit_범위_초과시_보정(self):
        """limit이 100을 초과하면 100으로 보정한다"""
        paginator = CursorPagination()
        qs = Article.objects.filter(title__startswith="커서테스트")
        results, info = paginator.paginate_queryset(qs, limit=200)
        self.assertEqual(info["page_size"], 100)

    def test_빈_쿼리셋(self):
        """빈 쿼리셋에 대해 빈 결과와 메타를 반환한다"""
        paginator = CursorPagination()
        qs = Article.objects.none()
        results, info = paginator.paginate_queryset(qs, limit=10)
        self.assertEqual(len(results), 0)
        self.assertFalse(info["has_next"])
        self.assertFalse(info["has_prev"])
        self.assertEqual(info["total_count"], 0)


class OffsetPaginationTest(TestCase):
    """OffsetPagination 검증"""

    @classmethod
    def setUpTestData(cls):
        """테스트용 기사 25건 생성"""
        cat = CategoryFactory(code="test_offset", name="오프셋")
        src = SourceFactory(name="오프셋테스트소스", domain="offset.test.com")
        for i in range(25):
            ArticleFactory(
                category=cat,
                source=src,
                title=f"오프셋 기사 {i}",
                url=f"https://offset.test.com/{i}",
            )

    def test_첫_페이지_조회(self):
        """page=1로 조회하면 첫 번째 페이지를 반환한다"""
        paginator = OffsetPagination()
        qs = Article.objects.filter(title__startswith="오프셋")
        results, info = paginator.paginate_queryset(qs, page=1, per_page=10)

        self.assertEqual(len(results), 10)
        self.assertEqual(info["type"], "offset")
        self.assertEqual(info["current_page"], 1)
        self.assertEqual(info["per_page"], 10)
        self.assertEqual(info["total_pages"], 3)
        self.assertEqual(info["total_count"], 25)

    def test_마지막_페이지_조회(self):
        """마지막 페이지에서는 나머지 항목만 반환한다"""
        paginator = OffsetPagination()
        qs = Article.objects.filter(title__startswith="오프셋")
        results, info = paginator.paginate_queryset(qs, page=3, per_page=10)

        self.assertEqual(len(results), 5)
        self.assertEqual(info["current_page"], 3)

    def test_초과_페이지_번호_보정(self):
        """전체 페이지 수를 초과하면 마지막 페이지로 보정한다"""
        paginator = OffsetPagination()
        qs = Article.objects.filter(title__startswith="오프셋")
        results, info = paginator.paginate_queryset(qs, page=999, per_page=10)

        self.assertEqual(info["current_page"], 3)

    def test_per_page_기본값_20(self):
        """per_page 미지정 시 기본값 20으로 조회한다"""
        paginator = OffsetPagination()
        qs = Article.objects.filter(title__startswith="오프셋")
        results, info = paginator.paginate_queryset(qs, page=1)

        self.assertEqual(info["per_page"], 20)

    def test_per_page_범위_보정(self):
        """per_page가 범위를 벗어나면 보정한다"""
        paginator = OffsetPagination()
        qs = Article.objects.filter(title__startswith="오프셋")

        # 최대 초과
        _, info = paginator.paginate_queryset(qs, page=1, per_page=200)
        self.assertEqual(info["per_page"], 100)

        # 0은 falsy이므로 기본값(20)으로 대체됨
        _, info2 = paginator.paginate_queryset(qs, page=1, per_page=0)
        self.assertEqual(info2["per_page"], 20)

        # 음수는 최소값(1)으로 보정됨
        _, info3 = paginator.paginate_queryset(qs, page=1, per_page=-5)
        self.assertEqual(info3["per_page"], 1)

    def test_빈_쿼리셋(self):
        """빈 쿼리셋에서도 총 페이지 수가 1이다"""
        paginator = OffsetPagination()
        qs = Article.objects.none()
        results, info = paginator.paginate_queryset(qs, page=1, per_page=10)

        self.assertEqual(len(results), 0)
        self.assertEqual(info["total_pages"], 1)
        self.assertEqual(info["total_count"], 0)
        self.assertEqual(info["current_page"], 1)

    def test_잘못된_page_타입_보정(self):
        """page가 문자열이면 정수로 변환한다"""
        paginator = OffsetPagination()
        qs = Article.objects.filter(title__startswith="오프셋")
        _, info = paginator.paginate_queryset(qs, page="abc", per_page=10)
        self.assertEqual(info["current_page"], 1)
