#!/bin/sh
# ============================================================
# Elasticsearch 초기화 스크립트
# nori 분석기 기반 뉴스 인덱스 생성 (03_DATABASE_ERD.md §5 매핑)
# 개발환경: shards=1, replicas=0
# ============================================================

set -e

ES_HOST="${ES_HOST:-http://elasticsearch:9200}"

echo "Elasticsearch 연결 대기 중..."
until curl -sf "${ES_HOST}/_cluster/health" > /dev/null 2>&1; do
  echo "  대기 중..."
  sleep 5
done
echo "Elasticsearch 연결 완료"

# analysis-nori 플러그인 확인
echo "nori 플러그인 확인 중..."
if ! curl -sf "${ES_HOST}/_cat/plugins" | grep -q "analysis-nori"; then
  echo "[경고] analysis-nori 플러그인이 설치되어 있지 않습니다."
  echo "  ES 컨테이너에서 수동 설치 필요: bin/elasticsearch-plugin install analysis-nori"
fi

# news 인덱스가 이미 존재하면 건너뛰기
if curl -sf "${ES_HOST}/news" > /dev/null 2>&1; then
  echo "news 인덱스가 이미 존재합니다. 건너뜁니다."
  exit 0
fi

echo "news 인덱스 생성 중..."
curl -X PUT "${ES_HOST}/news" \
  -H "Content-Type: application/json" \
  -d '{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "analysis": {
      "analyzer": {
        "nori_analyzer": {
          "type": "custom",
          "tokenizer": "nori_tokenizer",
          "filter": ["nori_part_of_speech", "lowercase"]
        }
      },
      "tokenizer": {
        "nori_tokenizer": {
          "type": "nori_tokenizer",
          "decompound_mode": "mixed"
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "id": { "type": "integer" },
      "title": {
        "type": "text",
        "analyzer": "nori_analyzer",
        "fields": {
          "keyword": { "type": "keyword" },
          "suggest": {
            "type": "completion",
            "analyzer": "nori_analyzer"
          }
        }
      },
      "summary": {
        "type": "text",
        "analyzer": "nori_analyzer"
      },
      "content": {
        "type": "text",
        "analyzer": "nori_analyzer"
      },
      "writer": {
        "type": "text",
        "fields": {
          "keyword": { "type": "keyword" }
        }
      },
      "write_date": {
        "type": "date",
        "format": "strict_date_optional_time||epoch_millis"
      },
      "category_id": { "type": "integer" },
      "category_name": { "type": "keyword" },
      "source_id": { "type": "integer" },
      "source_name": { "type": "keyword" },
      "keywords": { "type": "keyword" },
      "url": { "type": "keyword" },
      "image_url": { "type": "keyword" },
      "view_count": { "type": "integer" },
      "like_count": { "type": "integer" },
      "created_at": { "type": "date" }
    }
  }
}'

echo ""
echo "news 인덱스 생성 완료"
