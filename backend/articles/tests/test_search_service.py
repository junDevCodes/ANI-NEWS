"""SearchService 경계값/호환성 테스트."""

import types
from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase

from articles.services.search_service import SearchService


class SearchServiceTest(SimpleTestCase):
    """검색 서비스 안정성 테스트."""

    def setUp(self):
        self.service = SearchService()

    def test_total_int_형식_파싱(self):
        self.assertEqual(self.service._extract_total_count(7), 7)

    def test_total_dict_형식_파싱(self):
        self.assertEqual(self.service._extract_total_count({"value": 13, "relation": "eq"}), 13)

    def test_page_limit_경계값_보정(self):
        page, limit = self.service._normalize_pagination(0, 999)
        self.assertEqual(page, 1)
        self.assertEqual(limit, 50)

    @patch("articles.services.search_service.SearchService.search_elasticsearch")
    @patch("articles.services.search_service.SearchService.search_postgresql_fallback")
    def test_ES_실패시_fallback_호출(self, mock_fallback, mock_es):
        mock_es.side_effect = RuntimeError("ES down")
        mock_fallback.return_value = ([{"id": 1}], 1)

        rows, total = self.service.search("테스트", page=1, limit=10, category="경제")

        self.assertEqual(total, 1)
        self.assertEqual(rows[0]["id"], 1)
        mock_fallback.assert_called_once()

    def test_ES_검색_결과_직렬화(self):
        mock_es = MagicMock()
        mock_es.search.return_value = {
            "hits": {
                "total": {"value": 1},
                "hits": [
                    {
                        "_source": {
                            "id": 10,
                            "title": "제목",
                            "content": "본문",
                            "writer": "기자",
                            "keywords": ["AI"],
                        },
                        "_score": 3.14,
                        "highlight": {"title": ["<mark>제목</mark>"]},
                    }
                ],
            }
        }

        fake_es_module = types.SimpleNamespace(Elasticsearch=MagicMock(return_value=mock_es))
        with patch.dict("sys.modules", {"elasticsearch": fake_es_module}):
            rows, total = self.service.search_elasticsearch("제목", page=1, limit=10)

        self.assertEqual(total, 1)
        self.assertEqual(rows[0]["id"], 10)
        self.assertEqual(rows[0]["title_highlight"], "<mark>제목</mark>")
        self.assertEqual(rows[0]["search_score"], 3.14)
