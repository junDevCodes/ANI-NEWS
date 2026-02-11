#!/bin/sh
# ============================================================
# Elasticsearch 인덱스 초기화 스크립트
# news 인덱스 생성 (매핑 + 설정)
# ============================================================

set -e

ES_HOST="${ES_HOST:-http://elasticsearch:9200}"
INDEX_NAME="news"

echo "[ES Init] Elasticsearch 연결 대기 중..."
until curl -sf "${ES_HOST}/_cluster/health" > /dev/null 2>&1; do
    echo "[ES Init] Elasticsearch 준비 안됨, 5초 후 재시도..."
    sleep 5
done
echo "[ES Init] Elasticsearch 연결 성공"

# 인덱스 존재 여부 확인
if curl -sf "${ES_HOST}/${INDEX_NAME}" > /dev/null 2>&1; then
    echo "[ES Init] '${INDEX_NAME}' 인덱스가 이미 존재합니다. 스킵합니다."
    exit 0
fi

echo "[ES Init] '${INDEX_NAME}' 인덱스 생성 중..."

curl -sf -X PUT "${ES_HOST}/${INDEX_NAME}" \
  -H "Content-Type: application/json" \
  -d '{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "analysis": {
      "analyzer": {
        "korean": {
          "type": "custom",
          "tokenizer": "nori_tokenizer",
          "filter": ["lowercase", "nori_readingform"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "analyzer": "korean",
        "fields": {
          "keyword": { "type": "keyword", "ignore_above": 512 }
        }
      },
      "summary": {
        "type": "text",
        "analyzer": "korean"
      },
      "content": {
        "type": "text",
        "analyzer": "korean"
      },
      "keywords": {
        "type": "keyword"
      },
      "category_name": {
        "type": "keyword"
      },
      "category_label": {
        "type": "keyword"
      },
      "source_name": {
        "type": "keyword"
      },
      "url": {
        "type": "keyword"
      },
      "write_date": {
        "type": "date",
        "format": "strict_date_optional_time||yyyy-MM-dd HH:mm:ss||yyyy-MM-dd||epoch_millis"
      },
      "view_count": {
        "type": "integer"
      },
      "like_count": {
        "type": "integer"
      },
      "embedding": {
        "type": "dense_vector",
        "dims": 1536,
        "index": true,
        "similarity": "cosine"
      }
    }
  }
}'

echo ""
echo "[ES Init] '${INDEX_NAME}' 인덱스 생성 완료"

# 매핑 확인
echo "[ES Init] 인덱스 매핑 확인:"
curl -sf "${ES_HOST}/${INDEX_NAME}/_mapping" | head -c 500
echo ""
echo "[ES Init] 초기화 완료"
