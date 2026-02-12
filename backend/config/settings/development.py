"""
개발 환경 설정
PostgreSQL + pgvector (Docker) 기반
"""

import os

from config.settings.base import *  # noqa: F401, F403

# ============================================================
# 데이터베이스 설정 (PostgreSQL + pgvector)
# ============================================================

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.getenv("DB_NAME", "custom_news"),
        "USER": os.getenv("DB_USER", "ssafy"),
        "PASSWORD": os.getenv("DB_PASSWORD", "ssafy"),
        "HOST": os.getenv("DB_HOST", "localhost"),
        "PORT": os.getenv("DB_PORT", "5432"),
        "CONN_MAX_AGE": 60,
        "CONN_HEALTH_CHECKS": True,
        "OPTIONS": {
            "connect_timeout": 10,
        },
    }
}
