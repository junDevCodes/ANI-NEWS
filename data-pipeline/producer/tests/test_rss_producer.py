"""RSS 프로듀서 단위 테스트"""

from concurrent.futures import ThreadPoolExecutor
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

# 프로젝트 루트를 sys.path에 추가
_root = str(Path(__file__).resolve().parent.parent.parent)
if _root not in sys.path:
    sys.path.insert(0, _root)

from datetime import datetime, timedelta
from producer.rss_producer import (
    ArticleCrawler,
    KafkaNewsProducer,
    RSSNewsProducer,
    RSSParser,
    URLDeduplicator,
)


# ============================================================
# URLDeduplicator 테스트
# ============================================================


class URLDeduplicatorTest(unittest.TestCase):
    """URL 중복 검사기 테스트"""

    def setUp(self):
        self.dedup = URLDeduplicator()

    def test_처음_본_URL은_중복이_아님(self):
        self.assertFalse(self.dedup.is_duplicate("https://example.com/article/1"))

    def test_같은_URL은_중복(self):
        self.dedup.is_duplicate("https://example.com/article/1")
        self.assertTrue(self.dedup.is_duplicate("https://example.com/article/1"))

    def test_트레일링_슬래시_정규화(self):
        """URL 끝 슬래시가 다른 경우도 같은 URL로 인식한다"""
        self.dedup.is_duplicate("https://example.com/article/1/")
        self.assertTrue(self.dedup.is_duplicate("https://example.com/article/1"))

    def test_대소문자_정규화(self):
        """URL 대소문자가 다른 경우도 같은 URL로 인식한다"""
        self.dedup.is_duplicate("https://Example.COM/Article/1")
        self.assertTrue(self.dedup.is_duplicate("https://example.com/article/1"))

    def test_기존_URL_추가(self):
        """add_existing_urls로 추가한 URL은 중복으로 인식된다"""
        self.dedup.add_existing_urls(["https://example.com/old/1"])
        self.assertTrue(self.dedup.is_duplicate("https://example.com/old/1"))

    def test_seen_count(self):
        """seen_count는 확인된 고유 URL 수를 반환한다"""
        self.dedup.is_duplicate("https://a.com/1")
        self.dedup.is_duplicate("https://b.com/2")
        self.dedup.is_duplicate("https://a.com/1")  # 중복
        self.assertEqual(self.dedup.seen_count, 2)

    def test_동시성_환경에서_중복_검사_원자성(self):
        """동시에 같은 URL이 들어와도 최초 1건만 신규로 처리한다"""
        target_url = "https://example.com/race"

        def check():
            return self.dedup.is_duplicate(target_url)

        with ThreadPoolExecutor(max_workers=8) as executor:
            results = list(executor.map(lambda _: check(), range(30)))

        self.assertEqual(results.count(False), 1)
        self.assertEqual(results.count(True), 29)


# ============================================================
# RSSParser 테스트
# ============================================================


class RSSParserTest(unittest.TestCase):
    """RSS 파서 테스트"""

    def setUp(self):
        self.parser = RSSParser(user_agent="test-agent")

    @patch("producer.rss_producer.requests")
    @patch("producer.rss_producer.feedparser")
    def test_정상_피드_파싱(self, mock_fp, mock_requests):
        """정상적인 RSS 피드에서 뉴스 항목을 추출한다"""
        # requests 모킹
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.content = b"<rss><channel><item><title>Mocked</title></item></channel></rss>"
        mock_requests.get.return_value = mock_response

        mock_entry = MagicMock()
        mock_entry.title = "테스트 뉴스"
        mock_entry.link = "https://news.test/1"
        mock_entry.summary = "테스트 요약"
        mock_entry.published_parsed = (2026, 2, 6, 10, 0, 0, 0, 0, 0)
        mock_entry.author = "테스터"
        mock_entry.source.title = "테스트 매체"

        mock_feed = MagicMock()
        mock_feed.bozo = False
        mock_feed.entries = [mock_entry]
        mock_fp.parse.return_value = mock_feed

        items = list(self.parser.parse_feed("https://rss.test/feed"))

        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["title"], "테스트 뉴스")
        self.assertEqual(items[0]["link"], "https://news.test/1")

    @patch("producer.rss_producer.feedparser")
    def test_빈_피드(self, mock_fp):
        """비어있는 피드는 빈 리스트를 반환한다"""
        mock_feed = MagicMock()
        mock_feed.bozo = False
        mock_feed.entries = []
        mock_fp.parse.return_value = mock_feed

        items = list(self.parser.parse_feed("https://rss.test/empty"))

        self.assertEqual(len(items), 0)


# ============================================================
# RSSNewsProducer 통합 테스트
# ============================================================


class RSSNewsProducerTest(unittest.TestCase):
    """RSS 뉴스 프로듀서 통합 테스트"""

    def test_dry_run_모드_Kafka_미전송(self):
        """dry_run 모드에서는 Kafka로 전송하지 않는다"""
        producer = RSSNewsProducer(
            rss_feeds={"test": "https://rss.test/feed"},
            kafka_bootstrap_servers="localhost:9092",
            kafka_topic="test",
        )

        # parse_feed를 모킹하여 테스트 데이터 주입
        now_str = datetime.utcnow().isoformat()
        mock_items = [
            {"title": "뉴스1", "link": "https://news.test/1", "summary": "요약1",
             "published": now_str, "author": "테스터", "source_name": "테스트"},
        ]
        producer.parser.parse_feed = MagicMock(return_value=iter(mock_items))
        producer.kafka_producer.send = MagicMock()

        stats = producer.collect_and_produce(dry_run=True)

        # Kafka send가 호출되지 않아야 함
        producer.kafka_producer.send.assert_not_called()
        self.assertEqual(stats["total_new"], 1)
        self.assertEqual(stats["total_sent"], 1)

    def test_URL_중복_필터링(self):
        """이미 처리된 URL은 건너뛴다"""
        producer = RSSNewsProducer(
            rss_feeds={"test": "https://rss.test/feed"},
            kafka_bootstrap_servers="localhost:9092",
            kafka_topic="test",
        )

        # 동일 URL 항목 2개 (날짜 필터 통과를 위해 최근 날짜 제공)
        now_str = datetime.utcnow().isoformat()
        mock_items = [
            {"title": "뉴스1", "link": "https://news.test/1", "summary": "요약1",
             "published": now_str, "author": "", "source_name": ""},
            {"title": "뉴스1 중복", "link": "https://news.test/1", "summary": "요약1",
             "published": now_str, "author": "", "source_name": ""},
        ]
        producer.parser.parse_feed = MagicMock(return_value=iter(mock_items))

        stats = producer.collect_and_produce(dry_run=True)

        self.assertEqual(stats["total_parsed"], 2)
        self.assertEqual(stats["total_new"], 1)
        self.assertEqual(stats["total_skipped"], 1)

    def test_알_수_없는_카테고리_에러(self):
        """존재하지 않는 카테고리를 지정하면 에러를 반환한다"""
        producer = RSSNewsProducer(
            rss_feeds={"test": "https://rss.test/feed"},
            kafka_bootstrap_servers="localhost:9092",
            kafka_topic="test",
        )

        stats = producer.collect_and_produce(category="nonexistent")
        self.assertIn("error", stats)

    def test_빈_링크_스킵(self):
        """link가 없는 항목은 건너뛴다"""
        producer = RSSNewsProducer(
            rss_feeds={"test": "https://rss.test/feed"},
            kafka_bootstrap_servers="localhost:9092",
            kafka_topic="test",
        )

        mock_items = [
            {"title": "링크 없는 뉴스", "link": "", "summary": "요약",
             "published": "", "author": "", "source_name": ""},
        ]
        producer.parser.parse_feed = MagicMock(return_value=iter(mock_items))

        stats = producer.collect_and_produce(dry_run=True)

        self.assertEqual(stats["total_skipped"], 1)
        self.assertEqual(stats["total_new"], 0)


# ============================================================
# ArticleCrawler 테스트
# ============================================================


class ArticleCrawlerTest(unittest.TestCase):
    """기사 본문 크롤러 테스트"""

    def setUp(self):
        self.crawler = ArticleCrawler(max_retries=1)

    @patch("producer.rss_producer.requests")
    def test_article_태그에서_본문_추출(self, mock_requests_mod):
        """<article> 태그 내 <p> 태그에서 본문을 추출한다"""
        from bs4 import BeautifulSoup as RealBS

        html = """
        <html><body><article>
        <p>본문 내용이 여기에 있습니다. 이 내용은 100자가 넘어야 테스트를 통과할 수 있습니다. 
        동해물과 백두산이 마르고 닳도록 하느님이 보우하사 우리나라 만세. 
        무궁화 삼천리 화려강산 대한사람 대한으로 길이 보전하세. 
        이 기사는 테스트용 본문이며 충분한 길이를 가지고 있어야 추출 엔진이 작동합니다.</p>
        </article></body></html>
        """
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = html
        mock_response.raise_for_status = MagicMock()
        mock_requests_mod.get.return_value = mock_response

        result = self.crawler.crawl("https://news.test/article")
        # requests가 모킹되어 실제 요청은 없고, BeautifulSoup은 실제 동작
        self.assertIsInstance(result, dict)
        self.assertIn("content", result)
        self.assertIn("본문 내용이 여기에 있습니다", result["content"])

    @patch("producer.rss_producer.requests", None)
    def test_패키지_미설치시_빈_문자열(self):
        """requests 패키지가 없으면 빈 결과를 반환한다"""
        result = self.crawler.crawl("https://invalid.test/404")
        self.assertEqual(result, {"content": "", "category": ""})

    @patch("producer.rss_producer.requests")
    def test_네트워크_오류시_빈_문자열(self, mock_requests_mod):
        """네트워크 오류 발생 시 빈 결과를 반환한다"""
        mock_requests_mod.get.side_effect = Exception("Connection refused")
        result = self.crawler.crawl("https://down.test/error")
        self.assertEqual(result, {"content": "", "category": ""})


if __name__ == "__main__":
    unittest.main()
