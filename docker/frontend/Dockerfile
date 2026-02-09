# ============================================================
# ANI News Intelligence - 프론트엔드 (Vue 3 + Vite) 컨테이너
# 개발 환경: Vite dev server + HMR
# ============================================================

FROM node:20-alpine

WORKDIR /app

# 의존성 파일 복사 후 설치 (캐시 레이어 활용)
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci

EXPOSE 5173

CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]
