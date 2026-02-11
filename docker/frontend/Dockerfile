# ============================================================
# ANI News Intelligence - 프론트엔드 (Vue 3 + Vite) 멀티스테이지 빌드
# 타겟: dev (Vite HMR), prod (nginx 정적 파일 서빙)
# ============================================================

# === 의존성 설치 (공통) ===
FROM i14m104.p.ssafy.io:8088/ani-news/node:20-alpine AS deps

RUN corepack enable && corepack prepare pnpm@10.29.2 --activate

WORKDIR /app

COPY frontend/package.json frontend/pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile

# === 개발 타겟 (Vite dev server + HMR) ===
FROM deps AS dev

EXPOSE 5173
CMD ["sh", "-c", "pnpm dev --host 0.0.0.0"]

# === 빌드 스테이지 ===
FROM deps AS build

COPY frontend/ /app/
RUN pnpm run build

# === 프로덕션 타겟 (nginx로 정적 파일 서빙) ===
FROM i14m104.p.ssafy.io:8088/ani-news/nginx:1.27-alpine AS prod

# 빌드된 정적 파일 복사
COPY --from=build /app/dist /usr/share/nginx/html

# 프론트엔드 전용 nginx 설정
COPY docker/frontend/nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80
