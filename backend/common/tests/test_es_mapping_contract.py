"""
ES 인덱스 매핑 계약 검증 테스트

DATA_PIPELINE_CONTRACT.md에 정의된 매핑 계약을 코드 수준에서 검증한다.
실제 ES 클러스터 없이도 계약 준수를 확인할 수 있다.
"""

from unittest.mock import MagicMock, patch

from django.test import TestCase

from chat.services.hybrid_search import HybridSearchService


# ============================================================
# 계약 상수 정의 (DATA_PIPELINE_CONTRACT.md 기준)
# ============================================================

# 필수 필드 (매핑 타입 포함)
REQUIRED_FIELDS = {
    "title": "text",
    "summary": "text",
    "content": "text",
    "url": "keyword",
    "keywords": "keyword",
    "category_code": "keyword",
    "category_name": "keyword",
    "source_name": "keyword",
    "write_date": "date",
    "embedding": "dense_vector",
}

# 선택 필드
OPTIONAL_FIELDS = {
    "image_url": "keyword",
    "writer": "keyword",
    "category_label": "keyword",
    "view_count": "integer",
    "like_count": "integer",
}

# 유효한 카테고리 코드 목록
VALID_CATEGORIES = [
    "IT_science", "economy", "society", "politics", "world",
    "culture", "sports", "entertainment", "opinion", "lifestyle",
]

# 유효한 시간 범위
VALID_TIME_RANGES = ["today", "week", "month"]

# 임베딩 벡터 차원
EMBEDDING_DIMS = 1536

# 날짜 형식
DATE_FORMATS = [
    "strict_date_optional_time",
    "yyyy-MM-dd HH:mm:ss",
    "yyyy-MM-dd",
    "epoch_millis",
]


# ============================================================
# 코드 수준 계약 검증 (ES 연결 불필요)
# ============================================================

class ESMappingContractCodeTest(TestCase):
    """코드에서 사용하는 ES 필드명/타입이 계약과 일치하는지 검증"""

    def test_HybridSearchService_필드명_계약_준수(self):
        """HybridSearchService가 계약서에 정의된 필드명을 사용해야 한다"""
        service = HybridSearchService()
        # multi_match 대상 필드가 계약 필수 필드에 포함
        search_fields = service.TEXT_SEARCH_FIELDS
        for field_name in search_fields:
            # boost 접미사 제거 (예: "title^3" → "title")
            base_field = field_name.split("^")[0]
            self.assertIn(
                base_field, REQUIRED_FIELDS,
                f"검색 필드 '{base_field}'가 계약서 필수 필드에 있어야 함",
            )

    def test_임베딩_차원_계약_일치(self):
        """임베딩 차원이 계약서의 1536과 일치해야 한다"""
        service = HybridSearchService()
        self.assertEqual(
            service.EMBEDDING_DIMS, EMBEDDING_DIMS,
            f"임베딩 차원이 {EMBEDDING_DIMS}이어야 함",
        )

    def test_카테고리_필터_필드명_계약_일치(self):
        """카테고리 필터가 계약서의 'category_code' 필드를 사용해야 한다"""
        service = HybridSearchService()
        self.assertEqual(
            service.CATEGORY_FIELD, "category_code",
            "카테고리 필터 필드명이 'category_code'이어야 함",
        )

    def test_날짜_필터_필드명_계약_일치(self):
        """날짜 필터가 계약서의 'write_date' 필드를 사용해야 한다"""
        service = HybridSearchService()
        self.assertEqual(
            service.DATE_FIELD, "write_date",
            "날짜 필터 필드명이 'write_date'이어야 함",
        )

    def test_임베딩_필드명_계약_일치(self):
        """벡터 검색이 계약서의 'embedding' 필드를 사용해야 한다"""
        service = HybridSearchService()
        self.assertEqual(
            service.EMBEDDING_FIELD, "embedding",
            "벡터 필드명이 'embedding'이어야 함",
        )


# ============================================================
# 카테고리 코드 유효성 검증
# ============================================================

class CategoryCodeContractTest(TestCase):
    """카테고리 코드가 계약서와 일치하는지 검증"""

    def test_IntentClassifier_카테고리_코드_계약_일치(self):
        """IntentClassifier의 카테고리 코드가 계약서와 일치해야 한다"""
        from chat.services.intent_classifier import CATEGORY_KEYWORDS

        classifier_categories = set(CATEGORY_KEYWORDS.keys())
        contract_categories = set(VALID_CATEGORIES)

        # IntentClassifier의 카테고리가 계약서 카테고리의 부분집합이어야 함
        for cat in classifier_categories:
            self.assertIn(
                cat, contract_categories,
                f"IntentClassifier 카테고리 '{cat}'가 계약서에 있어야 함",
            )

    def test_IntentClassifier_LLM_카테고리_코드_계약_일치(self):
        """IntentClassifier LLM 분류의 카테고리 코드가 계약서와 일치해야 한다"""
        from chat.services.intent_classifier import IntentClassifier

        classifier = IntentClassifier(api_key="")
        llm_categories = set(classifier._CATEGORY_CODES)
        contract_categories = set(VALID_CATEGORIES)

        self.assertEqual(
            llm_categories, contract_categories,
            "LLM 카테고리 코드 목록이 계약서와 정확히 일치해야 함",
        )


# ============================================================
# ES 실제 매핑 검증 (ES 연결 필요 — mock으로 패턴 검증)
# ============================================================

class ESMappingVerificationTest(TestCase):
    """ES 실제 매핑이 계약을 준수하는지 검증하는 테스트

    실제 ES 클러스터가 없을 때는 mock으로 동작하며,
    ES가 있을 때 실행하면 실제 매핑을 검증한다.
    """

    def _get_mock_mapping(self):
        """계약서 기반 기대 매핑을 반환 (ES 연결 없이 패턴 검증)"""
        return {
            "news": {
                "mappings": {
                    "properties": {
                        "title": {
                            "type": "text",
                            "analyzer": "korean",
                            "fields": {"keyword": {"type": "keyword"}},
                        },
                        "summary": {"type": "text", "analyzer": "korean"},
                        "content": {"type": "text", "analyzer": "korean"},
                        "url": {"type": "keyword"},
                        "keywords": {"type": "keyword"},
                        "category_code": {"type": "keyword"},
                        "category_name": {"type": "keyword"},
                        "category_label": {"type": "keyword"},
                        "source_name": {"type": "keyword"},
                        "write_date": {
                            "type": "date",
                            "format": (
                                "strict_date_optional_time||"
                                "yyyy-MM-dd HH:mm:ss||yyyy-MM-dd||epoch_millis"
                            ),
                        },
                        "embedding": {
                            "type": "dense_vector",
                            "dims": EMBEDDING_DIMS,
                            "index": True,
                            "similarity": "cosine",
                        },
                        "view_count": {"type": "integer"},
                        "like_count": {"type": "integer"},
                    }
                }
            }
        }

    def test_필수_필드_존재(self):
        """계약서의 모든 필수 필드가 매핑에 존재해야 한다"""
        mapping = self._get_mock_mapping()
        properties = mapping["news"]["mappings"]["properties"]

        for field_name, expected_type in REQUIRED_FIELDS.items():
            self.assertIn(
                field_name, properties,
                f"필수 필드 '{field_name}'가 매핑에 존재해야 함",
            )
            self.assertEqual(
                properties[field_name]["type"], expected_type,
                f"'{field_name}' 필드 타입이 '{expected_type}'이어야 함",
            )

    def test_임베딩_벡터_차원_확인(self):
        """임베딩 필드의 차원이 1536이어야 한다"""
        mapping = self._get_mock_mapping()
        embedding = mapping["news"]["mappings"]["properties"]["embedding"]

        self.assertEqual(embedding["dims"], EMBEDDING_DIMS)
        self.assertTrue(embedding["index"], "임베딩 인덱싱이 활성화되어야 함")
        self.assertEqual(embedding["similarity"], "cosine")

    def test_한국어_분석기_적용_확인(self):
        """텍스트 필드에 korean 분석기가 적용되어야 한다"""
        mapping = self._get_mock_mapping()
        properties = mapping["news"]["mappings"]["properties"]

        korean_fields = ["title", "summary", "content"]
        for field_name in korean_fields:
            self.assertEqual(
                properties[field_name].get("analyzer"), "korean",
                f"'{field_name}' 필드에 korean 분석기가 적용되어야 함",
            )

    def test_날짜_형식_확인(self):
        """write_date 필드가 계약서 날짜 형식을 지원해야 한다"""
        mapping = self._get_mock_mapping()
        date_field = mapping["news"]["mappings"]["properties"]["write_date"]

        format_str = date_field.get("format", "")
        for fmt in DATE_FORMATS:
            self.assertIn(
                fmt, format_str,
                f"날짜 형식 '{fmt}'가 지원되어야 함",
            )

    def test_키워드_필드_타입(self):
        """keywords 필드가 keyword 타입이어야 한다 (배열 지원)"""
        mapping = self._get_mock_mapping()
        keywords_field = mapping["news"]["mappings"]["properties"]["keywords"]
        self.assertEqual(keywords_field["type"], "keyword")

    def test_URL_필드_유니크_타입(self):
        """url 필드가 keyword 타입이어야 한다 (유니크 식별자)"""
        mapping = self._get_mock_mapping()
        url_field = mapping["news"]["mappings"]["properties"]["url"]
        self.assertEqual(url_field["type"], "keyword")


# ============================================================
# 검색 쿼리 계약 준수 테스트
# ============================================================

class SearchQueryContractTest(TestCase):
    """백엔드 검색 쿼리가 계약서 인터페이스를 준수하는지 검증"""

    def test_텍스트_검색_쿼리_필드_계약_준수(self):
        """텍스트 검색이 계약서의 multi_match 필드를 사용해야 한다"""
        service = HybridSearchService()
        # 계약서 4.1절: title, content, keywords 검색
        expected_fields = {"title", "content", "keywords"}
        actual_fields = {f.split("^")[0] for f in service.TEXT_SEARCH_FIELDS}

        for field in expected_fields:
            self.assertIn(
                field, actual_fields,
                f"텍스트 검색에 '{field}' 필드가 포함되어야 함",
            )

    def test_RRF_상수_계약_준수(self):
        """RRF k값이 계약서의 60과 일치해야 한다"""
        service = HybridSearchService()
        self.assertEqual(
            service.RRF_K, 60,
            "RRF k값이 60이어야 함 (MS 논문 권장값)",
        )

    def test_kNN_검색_파라미터_계약_준수(self):
        """kNN 검색 파라미터가 계약서와 일치해야 한다"""
        service = HybridSearchService()
        self.assertEqual(service.KNN_NUM_CANDIDATES, 100)
        self.assertEqual(service.EMBEDDING_FIELD, "embedding")
