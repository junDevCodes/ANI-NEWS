#!/bin/bash
# ============================================================
# Kafka 토픽 초기화 스크립트
# KRaft 모드 Kafka 브로커에 필수 토픽을 생성한다.
# ============================================================

BOOTSTRAP_SERVER="${KAFKA_BOOTSTRAP_SERVER:-kafka:29092}"

echo "=== Kafka 토픽 초기화 시작 ==="
echo "브로커: ${BOOTSTRAP_SERVER}"

# 메인 뉴스 토픽 (3 파티션, category 기반 키로 순서 보장)
kafka-topics --bootstrap-server "${BOOTSTRAP_SERVER}" \
  --create --if-not-exists \
  --topic news \
  --partitions 3 \
  --replication-factor 1 \
  --config retention.ms=604800000 \
  --config cleanup.policy=delete

# DLQ (Dead Letter Queue) — 처리 실패 메시지 보관 (30일)
kafka-topics --bootstrap-server "${BOOTSTRAP_SERVER}" \
  --create --if-not-exists \
  --topic news.dlq \
  --partitions 1 \
  --replication-factor 1 \
  --config retention.ms=2592000000 \
  --config cleanup.policy=delete

# 임베딩/메타데이터 보강 완료 메시지
kafka-topics --bootstrap-server "${BOOTSTRAP_SERVER}" \
  --create --if-not-exists \
  --topic news.enriched \
  --partitions 3 \
  --replication-factor 1 \
  --config retention.ms=604800000

# 데이터 품질 알림
kafka-topics --bootstrap-server "${BOOTSTRAP_SERVER}" \
  --create --if-not-exists \
  --topic news.quality-alerts \
  --partitions 1 \
  --replication-factor 1 \
  --config retention.ms=604800000

echo ""
echo "=== 생성된 토픽 목록 ==="
kafka-topics --bootstrap-server "${BOOTSTRAP_SERVER}" --list

echo ""
echo "=== Kafka 토픽 초기화 완료 ==="
