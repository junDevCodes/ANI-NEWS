"""
테스트 전용 설정
SQLite 기반으로 빠르게 테스트를 실행합니다.
"""

from config.settings.base import *  # noqa: F401, F403


DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.MD5PasswordHasher",
]

