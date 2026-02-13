# ============================================================
# ANI News Intelligence - 백엔드 (Django 5.2) 멀티스테이지 빌드
# 타겟: dev (개발), prod (프로덕션)
# ============================================================

# 레지스트리 프리픽스 (개발: "" = Docker Hub, 프로덕션: 사설 레지스트리)
ARG REGISTRY_PREFIX=i14m104.p.ssafy.io:8088/ani-news/

# === 공통 베이스 ===
FROM ${REGISTRY_PREFIX}python:3.11-slim AS base

WORKDIR /app

# 시스템 의존성 설치 (psycopg2 빌드, healthcheck 용)
RUN apt-get update && apt-get install -y \
    gcc \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Python 의존성 설치 (캐시 레이어 활용)
COPY backend/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

# === 개발 타겟 (볼륨 마운트로 코드 주입) ===
FROM base AS dev

EXPOSE 8000
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]

# === 프로덕션 타겟 (gunicorn + collectstatic) ===
FROM base AS prod

# gunicorn 설치
RUN pip install --no-cache-dir gunicorn==23.0.0

# 애플리케이션 코드 복사
COPY backend/ /app/

# 환경변수 설정
ENV DJANGO_SETTINGS_MODULE=config.settings.production

# 정적 파일 수집 (빌드 타임)
RUN DJANGO_SECRET_KEY=build-placeholder \
    DB_HOST=localhost \
    python manage.py collectstatic --noinput 2>/dev/null || true

EXPOSE 8000

CMD ["gunicorn", "config.wsgi:application", \
     "--bind", "0.0.0.0:8000", \
     "--workers", "4", \
     "--timeout", "120", \
     "--access-logfile", "-", \
     "--error-logfile", "-"]
