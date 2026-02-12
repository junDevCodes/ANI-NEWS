"""데이터 품질 검증 Expectation Suite 정의.

Great Expectations 기반으로 뉴스 데이터의 품질을 검증하기 위한 규칙을 정의한다.
Bronze(원시) / Silver(정제) 레이어별 검증 규칙을 분리하여 관리한다.
"""

# ============================================================
# 유효 카테고리 코드
# ============================================================

VALID_CATEGORIES = [
    "IT_science",
    "economy",
    "society",
    "life_culture",
    "world",
    "politics",
    "sports",
    "entertainment",
]

# ============================================================
# Bronze 레이어 (원시 데이터) Expectation Suite
# ============================================================

NEWS_ARTICLE_SUITE = {
    "expectation_suite_name": "news_article_quality",
    "expectations": [
        # 필수 컬럼 존재
        {"expectation_type": "expect_column_to_exist", "kwargs": {"column": "title"}},
        {"expectation_type": "expect_column_to_exist", "kwargs": {"column": "url"}},
        {"expectation_type": "expect_column_to_exist", "kwargs": {"column": "category"}},
        # NULL 검증
        {
            "expectation_type": "expect_column_values_to_not_be_null",
            "kwargs": {"column": "title", "mostly": 0.99},
        },
        {
            "expectation_type": "expect_column_values_to_not_be_null",
            "kwargs": {"column": "url", "mostly": 0.99},
        },
        # 값 범위
        {
            "expectation_type": "expect_column_value_lengths_to_be_between",
            "kwargs": {"column": "title", "min_value": 5, "max_value": 300},
        },
        # URL 형식
        {
            "expectation_type": "expect_column_values_to_match_regex",
            "kwargs": {"column": "url", "regex": r"^https?://", "mostly": 0.99},
        },
        # 카테고리 제한
        {
            "expectation_type": "expect_column_values_to_be_in_set",
            "kwargs": {
                "column": "category",
                "value_set": VALID_CATEGORIES,
                "mostly": 0.95,
            },
        },
        # 중복 URL 검사
        {
            "expectation_type": "expect_column_values_to_be_unique",
            "kwargs": {"column": "url", "mostly": 0.98},
        },
        # 일간 기사 수 범위 (이상 감지)
        {
            "expectation_type": "expect_table_row_count_to_be_between",
            "kwargs": {"min_value": 10, "max_value": 5000},
        },
    ],
}


# ============================================================
# Silver 레이어 (정제 데이터) Expectation Suite
# ============================================================

SILVER_ARTICLE_SUITE = {
    "expectation_suite_name": "silver_article_quality",
    "expectations": [
        # Bronze 규칙 + 추가 검증
        {"expectation_type": "expect_column_to_exist", "kwargs": {"column": "title"}},
        {"expectation_type": "expect_column_to_exist", "kwargs": {"column": "url"}},
        {"expectation_type": "expect_column_to_exist", "kwargs": {"column": "category"}},
        {"expectation_type": "expect_column_to_exist", "kwargs": {"column": "write_date"}},
        # 100% NOT NULL (정제 후)
        {
            "expectation_type": "expect_column_values_to_not_be_null",
            "kwargs": {"column": "title"},
        },
        {
            "expectation_type": "expect_column_values_to_not_be_null",
            "kwargs": {"column": "url"},
        },
        {
            "expectation_type": "expect_column_values_to_not_be_null",
            "kwargs": {"column": "category"},
        },
        # URL 완전 유니크 (중복 제거 후)
        {
            "expectation_type": "expect_column_values_to_be_unique",
            "kwargs": {"column": "url"},
        },
        # 카테고리 100% 유효
        {
            "expectation_type": "expect_column_values_to_be_in_set",
            "kwargs": {"column": "category", "value_set": VALID_CATEGORIES},
        },
    ],
}
