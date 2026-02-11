"""
프로덕션 환경 설정
gunicorn + PostgreSQL + Redis + SSL 기반
"""

import os

from config.settings.base import *  # noqa: F401, F403

# ============================================================
# 보안 설정 (프로덕션 강화)
# ============================================================

DEBUG = False

# HTTPS 프록시 헤더 (nginx → gunicorn)
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# ============================================================
# 데이터베이스 설정 (커넥션 풀링 강화)
# ============================================================

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.getenv("DB_NAME", "custom_news"),
        "USER": os.getenv("DB_USER", "ssafy"),
        "PASSWORD": os.getenv("DB_PASSWORD", "ssafy"),
        "HOST": os.getenv("DB_HOST", "postgres"),
        "PORT": os.getenv("DB_PORT", "5432"),
        # 프로덕션: 커넥션 10분간 유지 (재생성 오버헤드 감소)
        "CONN_MAX_AGE": 600,
        "CONN_HEALTH_CHECKS": True,
        "OPTIONS": {
            "connect_timeout": 10,
        },
    }
}

# ============================================================
# 정적 파일 (collectstatic → nginx 서빙)
# ============================================================

STATIC_ROOT = BASE_DIR / "staticfiles"

# ============================================================
# 로깅 설정 (프로덕션: JSON 포맷 + WARNING 이상)
# ============================================================

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "json": {
            "format": '{"time":"%(asctime)s","level":"%(levelname)s","logger":"%(name)s","message":"%(message)s"}',
        },
    },
    "handlers": {
        "console": {
            "level": "WARNING",
            "class": "logging.StreamHandler",
            "formatter": "json",
        },
    },
    "root": {
        "handlers": ["console"],
        "level": "WARNING",
    },
    "loggers": {
        "django": {
            "handlers": ["console"],
            "level": "WARNING",
            "propagate": False,
        },
        "django.request": {
            "handlers": ["console"],
            "level": "ERROR",
            "propagate": False,
        },
        "common": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
        "accounts": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
        "articles": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
        "chat": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
    },
}
