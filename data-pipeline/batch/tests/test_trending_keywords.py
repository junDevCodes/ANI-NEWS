"""트렌드 키워드 추출 테스트."""

import unittest
from unittest.mock import patch

from batch.trending_keywords import extract_top_keywords, extract_trending_keywords


class TrendingKeywordsTest(unittest.TestCase):
    """트렌드 키워드 추출 규칙 테스트."""

    def test_불용어를_제외한다(self):
        articles = [
            {"title": "속보 뉴스 정치 경제"},
            {"title": "종합 뉴스 사회"},
        ]
        result = extract_trending_keywords(articles, top_n=5, min_df=1)
        tokens = [keyword for keyword, _count in result]
        self.assertNotIn("뉴스", tokens)
        self.assertNotIn("속보", tokens)

    def test_동의어를_정규화한다(self):
        articles = [
            {"title": "AI 산업 성장"},
            {"title": "인공지능 기업 발표"},
        ]
        result = extract_trending_keywords(articles, top_n=5, min_df=1)
        tokens = [keyword for keyword, _count in result]
        self.assertIn("AI", tokens)

    def test_AI와_코스피가_최소문서빈도_기준으로_함께_집계된다(self):
        articles = [
            {"title": "AI 코스피 급등"},
            {"title": "인공지능 정책 발표 코스피 상승"},
            {"title": "속보 뉴스 정치"},
        ]
        result = extract_top_keywords(
            articles,
            top_n=10,
            min_df=2,
            tokenizer_mode="rule",
            min_token_len=2,
        )
        keyword_map = dict(result)
        self.assertIn("AI", keyword_map)
        self.assertIn("코스피", keyword_map)
        self.assertEqual(keyword_map["AI"], 2)
        self.assertEqual(keyword_map["코스피"], 2)

    def test_한글_토큰_정규식이_깨지지_않고_동작한다(self):
        articles = [
            {"title": "노벨평화상 수상"},
            {"title": "이스라엘군 휴전 발효"},
        ]
        result = extract_top_keywords(
            articles,
            top_n=10,
            min_df=1,
            tokenizer_mode="rule",
            min_token_len=2,
        )
        tokens = [keyword for keyword, _count in result]
        self.assertIn("노벨평화상", tokens)
        self.assertIn("이스라엘군", tokens)

    def test_최소_문서빈도_이하_토큰은_제외한다(self):
        articles = [
            {"title": "AI 코스피 반등"},
            {"title": "AI 수직 인상"},
            {"title": "코스닥 변동성 확대"},
        ]
        result = extract_trending_keywords(articles, top_n=10, min_df=2)
        self.assertEqual(result[0][0], "AI")
        tokens = [keyword for keyword, _count in result]
        self.assertNotIn("코스닥", tokens)

    def test_조사_제거로_동일_키워드를_통합한다(self):
        articles = [
            {"title": "노벨평화상 수상"},
            {"title": "노벨평화상에 관한 집중"},
            {"title": "노벨평화상은 역대급 열기"},
        ]
        result = extract_top_keywords(articles, top_n=5, min_df=1)
        keyword_map = dict(result)

        self.assertIn("노벨평화상", keyword_map)
        self.assertNotIn("노벨평화상에", keyword_map)
        self.assertNotIn("노벨평화상은", keyword_map)
        self.assertEqual(keyword_map["노벨평화상"], 3)

    def test_누에는_조사_오탐으로_잘리지_않는다(self):
        articles = [
            {"title": "누에 산업 육성 정책"},
            {"title": "누에 사육 기술 개선"},
        ]
        result = extract_top_keywords(articles, top_n=5, min_df=1)
        keyword_map = dict(result)

        self.assertIn("누에", keyword_map)
        self.assertNotIn("누", keyword_map)
        self.assertEqual(keyword_map["누에"], 2)

    def test_추세_키워드는_베이스라인_대비_상승분을_반영한다(self):
        today_articles = [
            {"title": "마차도 노벨평화상"},
            {"title": "마차도 휴전"},
            {"title": "코스피 반등"},
        ]
        baseline_articles = [
            {"title": "코스피 상승"},
            {"title": "코스피 보합"},
            {"title": "코스피 강세"},
            {"title": "코스피 하락"},
            {"title": "코스피 하락"},
            {"title": "코스피 투자"},
            {"title": "코스피 거래"},
        ]

        top_keywords = extract_top_keywords(today_articles, top_n=10, min_df=1)
        trend_keywords = extract_trending_keywords(
            articles=today_articles,
            baseline_articles=baseline_articles,
            top_n=10,
            min_df=1,
            baseline_days=7,
        )
        top_tokens = [keyword for keyword, _count in top_keywords]
        trend_tokens = [keyword for keyword, _count in trend_keywords]

        self.assertIn("코스피", top_tokens)
        self.assertNotIn("코스피", trend_tokens)
        self.assertIn("마차도", trend_tokens)

    @patch("batch.trending_keywords._extract_title_tokens_konlpy")
    def test_konlpy_모드에서_형태소_경로를_우선한다(self, mock_konlpy):
        mock_konlpy.return_value = ["노벨평화상", "마차도"]
        result = extract_top_keywords(
            [{"title": "노벨평화상에 오른 마차도"}],
            top_n=5,
            min_df=1,
            tokenizer_mode="konlpy",
        )
        tokens = [keyword for keyword, _count in result]
        self.assertIn("노벨평화상", tokens)
        self.assertIn("마차도", tokens)

    @patch("batch.trending_keywords._extract_title_tokens_konlpy", side_effect=RuntimeError("konlpy 실패"))
    def test_konlpy_실패시_규칙기반으로_fallback한다(self, _mock_konlpy):
        result = extract_top_keywords(
            [{"title": "노벨평화상에 오른 마차도"}],
            top_n=5,
            min_df=1,
            tokenizer_mode="konlpy",
        )
        tokens = [keyword for keyword, _count in result]
        self.assertIn("노벨평화상", tokens)
        self.assertIn("마차도", tokens)


if __name__ == "__main__":
    unittest.main()
