# ============================================================
# ANI News Intelligence - 프론트엔드 (Vue 3 + Vite) 멀티스테이지 빌드
# 타겟: dev (Vite HMR), prod (nginx 정적 파일 서빙)
# ============================================================

# 레지스트리 프리픽스 (개발: "" = Docker Hub, 프로덕션: 사설 레지스트리)
ARG REGISTRY_PREFIX=i14m104.p.ssafy.io:8088/ani-news/

# === 의존성 설치 (공통) ===
FROM ${REGISTRY_PREFIX}node:20-alpine AS base

# pnpm 설치 및 환경 설정
ENV PNPM_HOME="/pnpm"
ENV PATH="$PNPM_HOME:$PATH"
RUN corepack enable

WORKDIR /app

# === 의존성 해결 (lock파일 활용 캐싱) ===
FROM base AS deps
COPY frontend/pnpm-lock.yaml frontend/package.json ./
# CI 환경 최적화 설치
RUN pnpm install --frozen-lockfile

# === 개발 타겟 (Vite dev server + HMR) ===
FROM base AS dev
COPY --from=deps /app/node_modules ./node_modules
COPY frontend/ .

EXPOSE 5173
CMD ["pnpm", "run", "dev", "--host", "0.0.0.0"]

# === 빌드 스테이지 ===
FROM base AS build
COPY --from=deps /app/node_modules ./node_modules
COPY frontend/ .
# docker-compose의 build.args → .env에서 주입
ARG VITE_API_BASE_URL=/api/v1
ARG VITE_GOOGLE_CLIENT_ID
ENV VITE_API_BASE_URL=${VITE_API_BASE_URL}
ENV VITE_GOOGLE_CLIENT_ID=${VITE_GOOGLE_CLIENT_ID}
RUN pnpm run build

# === 프로덕션 타겟 (nginx로 정적 파일 서빙) ===
FROM ${REGISTRY_PREFIX}nginx:1.27-alpine AS prod

# 빌드된 정적 파일 복사
COPY --from=build /app/dist /usr/share/nginx/html

# 프론트엔드 전용 nginx 설정 (경로 확인 필요)
COPY docker/frontend/nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
