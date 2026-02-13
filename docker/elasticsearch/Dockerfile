# ============================================================
# Elasticsearch + Nori 한국어 분석기 플러그인
# ============================================================

# 레지스트리 프리픽스 (개발: "" = Docker Hub, 프로덕션: 사설 레지스트리)
ARG REGISTRY_PREFIX=i14m104.p.ssafy.io:8088/ani-news/

FROM ${REGISTRY_PREFIX}docker.elastic.co/elasticsearch/elasticsearch:8.17.0

# Nori (한국어 형태소 분석기) 플러그인 설치
RUN bin/elasticsearch-plugin install analysis-nori
