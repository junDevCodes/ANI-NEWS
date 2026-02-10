#!/bin/bash
# ============================================================
# ANI News Intelligence - Let's Encrypt SSL 인증서 초기 발급
# EC2에서 최초 1회만 실행
# 사용법: bash scripts/init-ssl.sh
# ============================================================

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "${SCRIPT_DIR}")"

cd "${PROJECT_DIR}"

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

# .env에서 DOMAIN 읽기
if [ -f ".env" ]; then
    DOMAIN=$(grep -E "^DOMAIN=" .env | cut -d'=' -f2)
fi
DOMAIN="${DOMAIN:-bestai.kro.kr}"

# 이메일 설정 (Let's Encrypt 계정)
EMAIL="${CERTBOT_EMAIL:-admin@${DOMAIN}}"

echo -e "${GREEN}=== Let's Encrypt SSL 인증서 발급 ===${NC}"
echo -e "${GREEN}도메인: ${DOMAIN}${NC}"
echo -e "${GREEN}이메일: ${EMAIL}${NC}"

# 1단계: HTTP 전용 nginx 임시 시작 (인증서 없이)
echo -e "${GREEN}[1/3] HTTP 전용 nginx 시작 (인증서 챌린지용)${NC}"

# 임시 nginx 설정 (HTTP only, certbot challenge)
cat > /tmp/nginx-certbot.conf << 'NGINX_CONF'
events { worker_connections 1024; }
http {
    server {
        listen 80;
        server_name _;
        location /.well-known/acme-challenge/ {
            root /var/www/certbot;
        }
        location / {
            return 200 'SSL 인증서 발급 진행 중...';
            add_header Content-Type text/plain;
        }
    }
}
NGINX_CONF

# certbot 볼륨 생성
docker volume create --name ani-news_certbot_webroot 2>/dev/null || true
docker volume create --name ani-news_certbot_certs 2>/dev/null || true

# 임시 nginx 컨테이너 시작
docker run -d --name ani-certbot-nginx \
    -p 80:80 \
    -v /tmp/nginx-certbot.conf:/etc/nginx/nginx.conf:ro \
    -v ani-news_certbot_webroot:/var/www/certbot \
    nginx:alpine

echo -e "${GREEN}[2/3] Let's Encrypt 인증서 발급${NC}"

# certbot 인증서 발급
docker run --rm \
    -v ani-news_certbot_webroot:/var/www/certbot \
    -v ani-news_certbot_certs:/etc/letsencrypt \
    certbot/certbot certonly \
    --webroot \
    --webroot-path=/var/www/certbot \
    --email "${EMAIL}" \
    --agree-tos \
    --no-eff-email \
    -d "${DOMAIN}"

# 임시 nginx 정리
echo -e "${GREEN}[3/3] 임시 컨테이너 정리${NC}"
docker stop ani-certbot-nginx && docker rm ani-certbot-nginx
rm -f /tmp/nginx-certbot.conf

echo -e "${GREEN}=== SSL 인증서 발급 완료 ===${NC}"
echo -e "${GREEN}이제 프로덕션 배포가 가능합니다:${NC}"
echo -e "${YELLOW}  bash scripts/prod-deploy.sh --full${NC}"
