"""
Django 공통 설정 (base settings)
모든 환경에서 공유되는 설정을 정의합니다.
"""

import os
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv

# .env 파일 로드
load_dotenv()

# ============================================================
# 기본 경로 설정
# ============================================================

BASE_DIR = Path(__file__).resolve().parent.parent.parent

# ============================================================
# 보안 설정
# ============================================================

SECRET_KEY = os.getenv(
    "DJANGO_SECRET_KEY",
    "django-insecure-ik!d_*ub!r^qpich@k(-7mh=d#2b64kaq%qmzlihg1&+3o5j4!",
)

DEBUG = os.getenv("DJANGO_DEBUG", "True").lower() == "true"

if DEBUG:
    ALLOWED_HOSTS = os.getenv(
        "DJANGO_ALLOWED_HOSTS",
        "localhost,127.0.0.1,[::1]",
    ).split(",")
else:
    ALLOWED_HOSTS = os.getenv("DJANGO_ALLOWED_HOSTS", "").split(",")

# ============================================================
# 앱 등록
# ============================================================

INSTALLED_APPS = [
    # Django 기본 앱
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # 서드파티 앱
    "rest_framework",
    "rest_framework_simplejwt",
    "rest_framework_simplejwt.token_blacklist",
    "corsheaders",
    "django_filters",
    "drf_spectacular",
    # 로컬 앱
    "common",
    "accounts",
    "articles",
    "chat",
    "market",
    "dashboard",
]

# ============================================================
# 미들웨어
# ============================================================

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    # 커스텀 미들웨어
    "common.middleware.request_id.RequestIdMiddleware",
]

# ============================================================
# URL 설정
# ============================================================

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# ============================================================
# 커스텀 유저 모델
# ============================================================

AUTH_USER_MODEL = "accounts.User"

# ============================================================
# 비밀번호 검증
# ============================================================

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# ============================================================
# 국제화
# ============================================================

LANGUAGE_CODE = "ko-kr"

TIME_ZONE = "Asia/Seoul"

USE_I18N = True

USE_TZ = True

# ============================================================
# 정적 파일
# ============================================================

STATIC_URL = "static/"

# ============================================================
# 기본 PK 필드 타입
# ============================================================

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ============================================================
# Django REST Framework 설정
# ============================================================

REST_FRAMEWORK = {
    # 인증
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ],
    # 권한 (기본: 누구나 접근 가능, 뷰에서 개별 제어)
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.AllowAny",
    ],
    # 예외 핸들러
    "EXCEPTION_HANDLER": "common.exception_handlers.custom_exception_handler",
    # 필터링
    "DEFAULT_FILTER_BACKENDS": [
        "django_filters.rest_framework.DjangoFilterBackend",
    ],
    # Swagger 스키마
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
        "rest_framework.throttling.ScopedRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": "100/minute",
        "user": "300/minute",
        "auth_register": "5/minute",
        "auth_login": "10/minute",
        "auth_refresh": "30/minute",
        "chat_message": "10/minute",
        "chat_article": "10/minute",
        "article_write": "10/minute",
        "article_like": "60/minute",
    },
}

# ============================================================
# SimpleJWT 설정
# ============================================================

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=15),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "AUTH_HEADER_TYPES": ("Bearer",),
    "TOKEN_OBTAIN_SERIALIZER": "accounts.serializers.CustomTokenObtainPairSerializer",
}

# ============================================================
# CORS 설정 (개발환경)
# ============================================================

if DEBUG:
    CORS_ALLOW_ALL_ORIGINS = True
    CORS_ALLOWED_ORIGINS = []
else:
    CORS_ALLOW_ALL_ORIGINS = False
    CORS_ALLOWED_ORIGINS = [
        origin.strip()
        for origin in os.getenv("DJANGO_CORS_ALLOWED_ORIGINS", "").split(",")
        if origin.strip()
    ]
CORS_ALLOW_CREDENTIALS = True

CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.getenv("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",")
    if origin.strip()
]

if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SECURE_HSTS_SECONDS = 60 * 60 * 24 * 30
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True

# ============================================================
# drf-spectacular (Swagger) 설정
# ============================================================

SPECTACULAR_SETTINGS = {
    "TITLE": "ANI News Intelligence API",
    "DESCRIPTION": "SSAFY Custom News 백엔드 API 문서",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "TAGS": [
        {"name": "auth", "description": "인증 관련 API"},
        {"name": "articles", "description": "뉴스 기사 API"},
        {"name": "chat", "description": "AI 챗봇 API"},
        {"name": "market", "description": "시장 정보 API"},
        {"name": "dashboard", "description": "대시보드 API"},
        {"name": "admin-stats", "description": "관리자 통계 API"},
        {"name": "health", "description": "헬스체크 API"},
    ],
    "COMPONENT_SPLIT_REQUEST": True,
}

# ============================================================
# 로깅 설정
# ============================================================

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "verbose": {
            "format": "[{asctime}] [{levelname}] [{name}] {message}",
            "style": "{",
        },
    },
    "handlers": {
        "console": {
            "level": "INFO",
            "class": "logging.StreamHandler",
            "formatter": "verbose",
        },
    },
    "loggers": {
        "django": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": True,
        },
        "django.request": {
            "handlers": ["console"],
            "level": "WARNING",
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

# ============================================================
# 이메일 설정 (SMTP)
# ============================================================

EMAIL_BACKEND = os.getenv(
    "EMAIL_BACKEND",
    "django.core.mail.backends.console.EmailBackend",  # 개발: 콘솔 출력
)
EMAIL_HOST = os.getenv("EMAIL_HOST", "smtp.gmail.com")
EMAIL_PORT = int(os.getenv("EMAIL_PORT", "587"))
EMAIL_USE_TLS = os.getenv("EMAIL_USE_TLS", "True").lower() == "true"
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "")
DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL", "noreply@aninews.kr")

# 비밀번호 이력 검증 횟수
PASSWORD_HISTORY_COUNT = int(os.getenv("PASSWORD_HISTORY_COUNT", "5"))

# ============================================================
# Google OAuth2 설정
# ============================================================

GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "")
GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET", "")
GOOGLE_ADMIN_EMAILS = [
    email.strip().lower()
    for email in os.getenv("GOOGLE_ADMIN_EMAILS", "").split(",")
    if email.strip()
]

# ============================================================
# Airflow API 설정
# ============================================================

AIRFLOW_API_URL = os.getenv("AIRFLOW_API_URL", "http://airflow-webserver:8080")
AIRFLOW_API_USERNAME = os.getenv("AIRFLOW_API_USERNAME", "admin")
AIRFLOW_API_PASSWORD = os.getenv("AIRFLOW_API_PASSWORD", "admin")
AIRFLOW_DAG_DAILY_REPORT_ID = os.getenv("AIRFLOW_DAG_DAILY_REPORT_ID", "daily_report_dag")
AIRFLOW_DAG_REPORT_GENERATE_ID = os.getenv("AIRFLOW_DAG_REPORT_GENERATE_ID", "report_generate_dag")
AIRFLOW_DAG_REPORT_MISSING_SCAN_ID = os.getenv(
    "AIRFLOW_DAG_REPORT_MISSING_SCAN_ID",
    "report_missing_scan_dag",
)
REPORT_MISSING_SCAN_DAYS = int(os.getenv("REPORT_MISSING_SCAN_DAYS", "30"))

# ============================================================
# LLM/Embedding 설정
# ============================================================

LLM_TIMEOUT_SECONDS = int(os.getenv("LLM_TIMEOUT_SECONDS", "20"))

# Chatbot (Gemini only)
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

# Embedding (GMS OpenAI-compatible endpoint)
GMS_KEY = os.getenv("GMS_KEY", "")
GMS_OPENAI_BASE_URL = os.getenv(
    "GMS_OPENAI_BASE_URL",
    "https://gms.ssafy.io/gmsapi/api.openai.com/v1",
)
GMS_EMBEDDING_MODEL = os.getenv("GMS_EMBEDDING_MODEL", "text-embedding-3-small")
GMS_EMBEDDING_DIMENSIONS = int(os.getenv("GMS_EMBEDDING_DIMENSIONS", "1536"))

# ============================================================
# Elasticsearch 설정
# ============================================================

ES_URL = os.getenv("ES_URL", "http://localhost:9200")
ES_INDEX_NAME = "news"

# ============================================================
# Redis 설정
# ============================================================

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

# ============================================================
# 캐시 설정
# ============================================================

if REDIS_URL:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": REDIS_URL,
            "OPTIONS": {
                "socket_connect_timeout": 3,
                "socket_timeout": 3,
            },
            "KEY_PREFIX": "ani",
            "TIMEOUT": 300,  # 기본 TTL 5분
        }
    }
else:
    # Redis 미사용 시 로컬 메모리 캐시 (graceful fallback)
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "TIMEOUT": 300,
        }
    }

# ============================================================
# Kafka 설정
# ============================================================

KAFKA_BOOTSTRAP_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
KAFKA_TOPIC_NEWS = os.getenv("KAFKA_TOPIC_NEWS", "news")

# ============================================================
# HDFS 설정
# ============================================================

HDFS_URL = os.getenv("HDFS_URL", "http://localhost:9870")
HDFS_USER = os.getenv("HDFS_USER", "hdfs")
