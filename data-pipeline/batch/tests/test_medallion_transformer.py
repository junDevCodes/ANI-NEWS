"""Medallion 아키텍처 변환기 단위 테스트."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

_root = str(Path(__file__).resolve().parent.parent.parent)
if _root not in sys.path:
    sys.path.insert(0, _root)

from batch.medallion_transformer import MedallionTransformer


class BronzeToSilverPythonTest(unittest.TestCase):
    """Python 기반 Bronze→Silver 변환 테스트."""

    def setUp(self):
        self.transformer = MedallionTransformer()
        self.articles = [
            {
                "title": "테스트 기사 제목 하나",
                "link": "https://news.test/1",
                "summary": "요약 1",
                "content": "본문 내용 1",
                "category": "IT_science",
                "writer": "기자1",
                "published": "2026-02-06T10:00:00",
                "source_name": "테스트 매체",
                "keywords": ["AI", "빅데이터"],
            },
            {
                "title": "테스트 기사 제목 둘",
                "link": "https://news.test/2",
                "summary": "요약 2",
                "content": "본문 내용 2",
                "category": "economy",
                "author": "기자2",
                "published": "2026-02-06T11:00:00",
                "source_name": "테스트 매체2",
                "keywords": ["경제", "환율"],
            },
        ]

    def test_빈_목록_변환(self):
        """빈 기사 목록은 빈 결과를 반환한다"""
        result = self.transformer.bronze_to_silver_python([])
        self.assertEqual(result, [])

    def test_기본_변환(self):
        """Bronze→Silver 변환이 올바른 필드를 생성한다"""
        result = self.transformer.bronze_to_silver_python(self.articles)
        self.assertEqual(len(result), 2)
        # Silver 필드 존재 확인
        for article in result:
            self.assertIn("title", article)
            self.assertIn("url", article)
            self.assertIn("summary", article)
            self.assertIn("content", article)
            self.assertIn("category", article)
            self.assertIn("writer", article)
            self.assertIn("write_date", article)
            self.assertIn("keywords", article)

    def test_link_to_url_변환(self):
        """link 필드가 url로 변환된다"""
        result = self.transformer.bronze_to_silver_python(self.articles)
        urls = [a["url"] for a in result]
        self.assertIn("https://news.test/1", urls)
        self.assertIn("https://news.test/2", urls)

    def test_URL_중복_제거(self):
        """동일 URL 기사가 중복 제거된다"""
        dup_articles = self.articles + [
            {
                "title": "중복 기사",
                "link": "https://news.test/1",
                "category": "IT_science",
            },
        ]
        result = self.transformer.bronze_to_silver_python(dup_articles)
        self.assertEqual(len(result), 2)

    def test_title_없는_기사_필터링(self):
        """title이 없는 기사는 제외된다"""
        no_title = [
            {"link": "https://news.test/no-title", "category": "IT_science"},
        ] + self.articles
        result = self.transformer.bronze_to_silver_python(no_title)
        self.assertEqual(len(result), 2)

    def test_URL_없는_기사_필터링(self):
        """URL이 없는 기사는 제외된다"""
        no_url = [
            {"title": "URL 없는 기사", "category": "IT_science"},
        ] + self.articles
        result = self.transformer.bronze_to_silver_python(no_url)
        self.assertEqual(len(result), 2)

    def test_카테고리_기본값(self):
        """카테고리 없으면 '미분류'로 설정된다"""
        articles = [
            {
                "title": "카테고리 없는 기사",
                "link": "https://news.test/no-cat",
            },
        ]
        result = self.transformer.bronze_to_silver_python(articles)
        self.assertEqual(result[0]["category"], "미분류")

    def test_author_to_writer_변환(self):
        """author 필드가 writer로 변환된다"""
        result = self.transformer.bronze_to_silver_python(self.articles)
        writers = {a["url"]: a["writer"] for a in result}
        self.assertEqual(writers["https://news.test/2"], "기자2")

    def test_title_길이_제한_300(self):
        """제목이 300자로 잘린다"""
        long_title = [
            {
                "title": "가" * 500,
                "link": "https://news.test/long",
                "category": "IT_science",
            },
        ]
        result = self.transformer.bronze_to_silver_python(long_title)
        self.assertEqual(len(result[0]["title"]), 300)

    def test_파일_저장(self):
        """output_path 지정 시 JSON 파일이 생성된다"""
        with tempfile.TemporaryDirectory() as tmpdir:
            output = str(Path(tmpdir) / "silver" / "articles.json")
            result = self.transformer.bronze_to_silver_python(self.articles, output_path=output)
            self.assertTrue(Path(output).exists())
            with open(output, encoding="utf-8") as f:
                saved = json.load(f)
            self.assertEqual(len(saved), len(result))


class NormalizeKeywordsTest(unittest.TestCase):
    """키워드 정규화 테스트."""

    def setUp(self):
        self.transformer = MedallionTransformer()

    def test_리스트_키워드(self):
        """리스트 키워드가 그대로 반환된다"""
        result = self.transformer._normalize_keywords(["AI", "빅데이터"])
        self.assertEqual(result, ["AI", "빅데이터"])

    def test_문자열_JSON_키워드(self):
        """JSON 문자열 키워드가 파싱된다"""
        result = self.transformer._normalize_keywords('["AI", "ML"]')
        self.assertEqual(result, ["AI", "ML"])

    def test_쉼표_구분_문자열(self):
        """쉼표 구분 문자열이 파싱된다"""
        result = self.transformer._normalize_keywords("AI, 빅데이터, 클라우드")
        self.assertEqual(result, ["AI", "빅데이터", "클라우드"])

    def test_중복_키워드_제거(self):
        """대소문자 무시 중복 키워드가 제거된다"""
        result = self.transformer._normalize_keywords(["AI", "ai", "ML"])
        self.assertEqual(len(result), 2)

    def test_키워드_50자_제한(self):
        """개별 키워드가 50자로 잘린다"""
        long_kw = "가" * 100
        result = self.transformer._normalize_keywords([long_kw])
        self.assertEqual(len(result[0]), 50)

    def test_최대_20개_키워드(self):
        """키워드가 최대 20개로 제한된다"""
        many_kw = [f"keyword_{i}" for i in range(30)]
        result = self.transformer._normalize_keywords(many_kw)
        self.assertEqual(len(result), 20)

    def test_비문자열_키워드_무시(self):
        """문자열이 아닌 키워드는 무시된다"""
        result = self.transformer._normalize_keywords([123, "AI", None, "ML"])
        self.assertEqual(result, ["AI", "ML"])

    def test_None_입력(self):
        """None 입력은 빈 리스트를 반환한다"""
        result = self.transformer._normalize_keywords(None)
        self.assertEqual(result, [])


if __name__ == "__main__":
    unittest.main()
