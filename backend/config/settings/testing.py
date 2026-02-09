"""
테스트 환경 설정
외부 서비스(ES, Redis, Kafka) 없이 SQLite 인메모리 DB로 빠른 테스트 실행
"""

from config.settings.base import *  # noqa: F401, F403

# ============================================================
# 데이터베이스 (SQLite 인메모리 — 빠른 테스트)
# ============================================================

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}

# ============================================================
# 패스워드 해싱 (테스트 속도 최적화)
# ============================================================

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.MD5PasswordHasher",
]

# ============================================================
# 외부 서비스 비활성화
# ============================================================

ELASTICSEARCH_URL = None
ES_URL = None
REDIS_URL = None
KAFKA_BOOTSTRAP_SERVERS = None
OPENAI_API_KEY = ""
GEMINI_API_KEY = ""

# ============================================================
# Throttling 비활성화 (API 테스트 원활히 수행)
# ============================================================

REST_FRAMEWORK = {
    **REST_FRAMEWORK,  # noqa: F405
    "DEFAULT_THROTTLE_CLASSES": [],
    "DEFAULT_THROTTLE_RATES": {},
}

# ============================================================
# 로깅 최소화
# ============================================================

LOGGING = {
    "version": 1,
    "disable_existing_loggers": True,
    "handlers": {
        "null": {
            "class": "logging.NullHandler",
        },
    },
    "root": {
        "handlers": ["null"],
        "level": "CRITICAL",
    },
}

# ============================================================
# 캐싱 (로컬 메모리)
# ============================================================

CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
    }
}

# ============================================================
# 디버그 설정
# ============================================================

DEBUG = False
