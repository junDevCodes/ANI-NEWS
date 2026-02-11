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
    "IT_science": "https://news.google.com/rss/topics/CAAqIggKIhxDQkFTRHdvSkwyMHZNR1ptZHpWbUVnSnJieWdBUAE?hl=ko&gl=KR&ceid=KR:ko",
    "economy": "https://news.google.com/rss/topics/CAAqIggKIhxDQkFTRHdvSkwyMHZNRGx6TVdZU0FtdHlLQUFQAQ?hl=ko&gl=KR&ceid=KR:ko",
    "society": "https://news.google.com/rss/topics/CAAqIggKIhxDQkFTRHdvSkwyMHZNRFp0Y2pJU0FtdHlLQUFQAQ?hl=ko&gl=KR&ceid=KR:ko",
    "life_culture": "https://news.google.com/rss/topics/CAAqIggKIhxDQkFTRHdvSkwyMHZNR3B6Y1RnU0FtdHlLQUFQAQ?hl=ko&gl=KR&ceid=KR:ko",
    "world": "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx1YlY4U0FtdHlHZ0pMVWlnQVAB?hl=ko&gl=KR&ceid=KR:ko",
    "politics": "https://news.google.com/rss/topics/CAAqIQgKIhtDQkFTRGdvSUwyMHZNRFZ4ZERJU0FtdHlLQUFQAQ?hl=ko&gl=KR&ceid=KR:ko",
    "sports": "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRFp1ZEdvU0FtdHlHZ0pMVWlnQVAB?hl=ko&gl=KR&ceid=KR:ko",
    "entertainment": "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNREpxYW5RU0FtdHlHZ0pMVWlnQVAB?hl=ko&gl=KR&ceid=KR:ko",
}

# ============================================================
# 수집 설정
# ============================================================

# RSS 폴링 간격 (초)
RSS_POLL_INTERVAL = int(os.getenv("RSS_POLL_INTERVAL", "300"))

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
