"""데이터 파이프라인 공통 설정

환경변수 또는 기본값으로 Kafka, DB, ES 등 외부 서비스 연결 정보를 관리한다.
"""

import os

from dotenv import load_dotenv

load_dotenv()

# ============================================================
# Kafka 설정
# ============================================================

KAFKA_BOOTSTRAP_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
KAFKA_TOPIC_NEWS = os.getenv("KAFKA_TOPIC_NEWS", "news")
KAFKA_TOPIC_DLQ = os.getenv("KAFKA_TOPIC_DLQ", "news.dlq")
KAFKA_TOPIC_HDFS_SYNC = os.getenv("KAFKA_TOPIC_HDFS_SYNC", "news.hdfs-sync")
KAFKA_TOPIC_ENRICHED = os.getenv("KAFKA_TOPIC_ENRICHED", "news.enriched")
KAFKA_TOPIC_QUALITY_ALERTS = os.getenv("KAFKA_TOPIC_QUALITY_ALERTS", "news.quality-alerts")

# Schema Registry (Avro 스키마 관리)
SCHEMA_REGISTRY_URL = os.getenv("SCHEMA_REGISTRY_URL", "http://localhost:8081")

# Kafka 인증 (SASL/PLAIN, 비어있으면 인증 없이 연결)
KAFKA_USERNAME = os.getenv("KAFKA_USERNAME", "")
KAFKA_PASSWORD = os.getenv("KAFKA_PASSWORD", "")

# ============================================================
# PostgreSQL 설정
# ============================================================

DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "5432")
DB_NAME = os.getenv("DB_NAME", "custom_news")
DB_USERNAME = os.getenv("DB_USERNAME", "ssafy")
DB_PASSWORD = os.getenv("DB_PASSWORD", "ssafy")

# ============================================================
# Elasticsearch 설정
# ============================================================

ES_URL = os.getenv("ES_URL", "http://localhost:9200")
ES_INDEX_NAME = os.getenv("ES_INDEX_NAME", "news")

# ============================================================
# HDFS 설정
# ============================================================

HDFS_URL = os.getenv("HDFS_URL", "http://localhost:9870")
HDFS_USER = os.getenv("HDFS_USER", "hdfs")

# ============================================================
# RSS 피드 URL (카테고리별 Google News RSS)
# ============================================================

RSS_FEEDS = {
    "top_stories": "https://news.google.com/rss?hl=ko&gl=KR&ceid=KR%3Ako",
    "IT_science": "https://news.google.com/rss/search?q=IT%20%EA%B3%BC%ED%95%99&hl=ko&gl=KR&ceid=KR%3Ako",
    "economy": "https://news.google.com/rss/search?q=%EA%B2%BD%EC%A0%9C&hl=ko&gl=KR&ceid=KR%3Ako",
    "society": "https://news.google.com/rss/search?q=%EC%82%AC%ED%9A%8C&hl=ko&gl=KR&ceid=KR%3Ako",
    "life_culture": "https://news.google.com/rss/search?q=%EC%83%9D%ED%99%9C%20%EB%AC%B8%ED%99%94&hl=ko&gl=KR&ceid=KR%3Ako",
    "world": "https://news.google.com/rss/search?q=%EC%84%B8%EA%B3%84&hl=ko&gl=KR&ceid=KR%3Ako",
    "politics": "https://news.google.com/rss/search?q=%EC%A0%95%EC%B9%98&hl=ko&gl=KR&ceid=KR%3Ako",
    "sports": "https://news.google.com/rss/search?q=%EC%8A%A4%ED%8F%AC%EC%B8%A0&hl=ko&gl=KR&ceid=KR%3Ako",
    "entertainment": "https://news.google.com/rss/search?q=%EC%97%B0%EC%98%88&hl=ko&gl=KR&ceid=KR%3Ako",
}

# ============================================================
# 수집 설정
# ============================================================

# RSS 폴링 간격 (초)
RSS_POLL_INTERVAL = int(os.getenv("RSS_POLL_INTERVAL", "3600"))

# 수집 기사 최대 날짜 제한 (시간 단위, 기본 24시간)
RSS_MAX_AGE_HOURS = int(os.getenv("RSS_MAX_AGE_HOURS", "24"))

# HTTP 요청 타임아웃 (초)
HTTP_TIMEOUT = int(os.getenv("HTTP_TIMEOUT", "10"))

# HTTP 요청 재시도 횟수
HTTP_MAX_RETRIES = int(os.getenv("HTTP_MAX_RETRIES", "3"))

# HTTP User-Agent
HTTP_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)

# ============================================================
# Embedding 설정 (GMS OpenAI-compatible endpoint)
# ============================================================

GMS_KEY = os.getenv("GMS_KEY", "")
GMS_OPENAI_BASE_URL = os.getenv(
    "GMS_OPENAI_BASE_URL",
    "https://gms.ssafy.io/gmsapi/api.openai.com/v1",
)
GMS_EMBEDDING_MODEL = os.getenv("GMS_EMBEDDING_MODEL", "text-embedding-3-small")
GMS_EMBEDDING_DIMENSIONS = int(os.getenv("GMS_EMBEDDING_DIMENSIONS", "1536"))

# ============================================================
# 모니터링 설정
# ============================================================

# Prometheus 메트릭 HTTP 서버 포트
METRICS_PORT = int(os.getenv("METRICS_PORT", "8001"))
METRICS_ENABLED = os.getenv("METRICS_ENABLED", "false").lower() == "true"
