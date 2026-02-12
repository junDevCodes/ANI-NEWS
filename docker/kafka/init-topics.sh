#!/bin/bash
# ============================================================
# Kafka 토픽 초기화 스크립트
# 4개 토픽 생성: news, news.dlq, news.enriched, news.quality-alerts
# ============================================================

set -e

BOOTSTRAP="${KAFKA_BOOTSTRAP_SERVER:-kafka:29092}"

echo "[Kafka Init] Kafka 연결 대기 중..."
until kafka-topics --bootstrap-server "${BOOTSTRAP}" --list > /dev/null 2>&1; do
    echo "[Kafka Init] Kafka 준비 안됨, 5초 후 재시도..."
    sleep 5
done
echo "[Kafka Init] Kafka 연결 성공"

# 토픽 생성 함수 (존재하면 스킵)
create_topic() {
    local topic=$1
    local partitions=$2
    local replication=$3

    if kafka-topics --bootstrap-server "${BOOTSTRAP}" --describe --topic "${topic}" > /dev/null 2>&1; then
        echo "[Kafka Init] '${topic}' 토픽이 이미 존재합니다. 스킵합니다."
    else
        echo "[Kafka Init] '${topic}' 토픽 생성 중 (파티션: ${partitions}, 레플리카: ${replication})..."
        kafka-topics --bootstrap-server "${BOOTSTRAP}" \
            --create \
            --topic "${topic}" \
            --partitions "${partitions}" \
            --replication-factor "${replication}" \
            --if-not-exists
        echo "[Kafka Init] '${topic}' 토픽 생성 완료"
    fi
}

# === 토픽 생성 ===
# 메인 뉴스 토픽 (3 파티션 — 카테고리 기반 파티셔닝)
create_topic "news" 3 1

# Dead Letter Queue (처리 실패 메시지)
create_topic "news.dlq" 1 1

# 임베딩/메타데이터 enriched 뉴스
create_topic "news.enriched" 3 1

# 데이터 품질 알림
create_topic "news.quality-alerts" 1 1

# === 생성 결과 확인 ===
echo ""
echo "[Kafka Init] 전체 토픽 목록:"
kafka-topics --bootstrap-server "${BOOTSTRAP}" --list

echo ""
echo "[Kafka Init] 초기화 완료"
