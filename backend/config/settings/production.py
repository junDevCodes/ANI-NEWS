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

# HTTPS 리다이렉트 (HTTP → HTTPS 강제)
SECURE_SSL_REDIRECT = True

# 쿠키 보안 (HTTPS 전송만 허용)
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True

# MIME 스니핑 방지
SECURE_CONTENT_TYPE_NOSNIFF = True

# HSTS 설정 (1년, 서브도메인 포함, preload 목록 등록)
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True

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
