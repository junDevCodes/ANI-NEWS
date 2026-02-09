# ============================================================
# ANI News Intelligence - 백엔드 (Django 5.2) 컨테이너
# 개발 환경: runserver + 볼륨 마운트로 핫 리로드
# ============================================================

FROM python:3.11-slim

WORKDIR /app

# 시스템 의존성 설치 (psycopg2 빌드, healthcheck 용)
RUN apt-get update && apt-get install -y \
    gcc \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Python 의존성 설치 (시스템 레벨 — 볼륨 마운트와 충돌 없음)
COPY backend/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

EXPOSE 8000

CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
