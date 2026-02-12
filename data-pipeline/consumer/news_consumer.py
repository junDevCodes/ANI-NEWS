"""Kafka 뉴스 컨슈머.

Kafka 토픽에서 받은 뉴스 메시지를 검증한 뒤 PostgreSQL/Elasticsearch/HDFS에 분산 저장한다.
저장소별 실패는 격리되며, 메시지 유효성 오류는 즉시 드롭하여 독성 메시지 재처리를 방지한다.
처리 실패 메시지는 DLQ(Dead Letter Queue)로 전송되어 후속 분석에 활용된다.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

_root = str(Path(__file__).resolve().parent.parent)
if _root not in sys.path:
    sys.path.insert(0, _root)

from common.logger import get_logger
from common.message_schema import MessageValidationError, normalize_message

logger = get_logger("news_consumer")

try:
    from confluent_kafka import Consumer, KafkaError, Producer
except ImportError:
    Consumer = None  # type: ignore
    KafkaError = None  # type: ignore
    Producer = None  # type: ignore


class ProcessResult:
    """단일 메시지 처리 결과."""

    def __init__(self, message: Dict[str, Any]):
        self.message = message
        self.pg_id: Optional[int] = None
        self.pg_success: bool = False
        self.es_success: bool = False
        self.hdfs_success: bool = False
        self.hdfs_collision_resolved: bool = False
        self.drop_message: bool = False
        self.errors: List[str] = []

    @property
    def any_success(self) -> bool:
        return self.pg_success or self.es_success or self.hdfs_success

    @property
    def all_success(self) -> bool:
        return self.pg_success and self.es_success and self.hdfs_success


class NewsConsumer:
    """confluent-kafka 기반 뉴스 메시지 컨슈머.

    메시지를 다중 저장소(PG/ES/HDFS)에 분산 저장하고,
    처리 실패 메시지는 DLQ 토픽으로 전송한다.
    """

    DLQ_TOPIC = "news.dlq"
    MAX_RETRIES = 3

    def __init__(
        self,
        bootstrap_servers: str = "localhost:9092",
        topic: str = "news",
        group_id: str = "news-processor",
        db_config: Optional[Dict[str, Any]] = None,
        es_url: str = "http://localhost:9200",
        es_index: str = "news",
        hdfs_url: str = "http://localhost:9870",
        hdfs_user: str = "hdfs",
        hdfs_base_path: str = "/user/news/realtime/",
        skip_pg: bool = False,
        skip_es: bool = False,
        skip_hdfs: bool = False,
        dlq_topic: str = "",
        hdfs_sync_topic: str = "",
        gms_key: str = "",
        gms_model: str = "",
        gms_dimensions: int = 0,
        gms_base_url: str = "",
        batch_size: int = 50,
    ):
        self._bootstrap_servers = bootstrap_servers
        self._topic = topic
        self._group_id = group_id
        self._consumer = None
        self._dlq_producer = None
        self._hdfs_sync_producer = None
        self._dlq_topic = dlq_topic or self.DLQ_TOPIC
        self._hdfs_sync_topic = (hdfs_sync_topic or "").strip()
        self._batch_size = max(1, int(batch_size or 1))

        self._pg_storage = None
        self._es_storage = None
        self._hdfs_storage = None
        self._embedding_service = None

        if not skip_pg and db_config:
            from consumer.storage.pg_storage import PostgreSQLStorage

            self._pg_storage = PostgreSQLStorage(db_config)

        if not skip_es:
            from consumer.storage.es_storage import ElasticsearchStorage

            self._es_storage = ElasticsearchStorage(es_url, es_index)

        if not skip_hdfs:
            from consumer.storage.hdfs_storage import HDFSStorage

            self._hdfs_storage = HDFSStorage(hdfs_url, hdfs_user, hdfs_base_path)

        # 임베딩 인리치먼트: GMS_KEY가 있으면 적재 시점에 임베딩 생성
        if gms_key:
            try:
                from batch.embedding_service import EmbeddingService

                self._embedding_service = EmbeddingService(
                    api_key=gms_key,
                    model=gms_model or "",
                    dimensions=gms_dimensions or 0,
                    base_url=gms_base_url or "",
                    db_config=db_config or {},
                )
                logger.info("임베딩 인리치먼트 활성화 (모델=%s)", gms_model or "default")
            except Exception:
                logger.warning("임베딩 서비스 초기화 실패, 임베딩 없이 진행", exc_info=True)

        self.stats = {
            "total_consumed": 0,
            "batch_flushes": 0,
            "pg_success": 0,
            "pg_failed": 0,
            "pg_skipped": 0,
            "embedding_success": 0,
            "embedding_failed": 0,
            "embedding_skipped": 0,
            "es_success": 0,
            "es_failed": 0,
            "es_skipped": 0,
            "hdfs_success": 0,
            "hdfs_failed": 0,
            "hdfs_skipped": 0,
            "hdfs_collision_resolved": 0,
            "hdfs_sync_enqueued": 0,
            "hdfs_sync_failed": 0,
            "parse_errors": 0,
            "committed_offsets": 0,
            "dlq_sent": 0,
        }

    def _get_consumer(self):
        """confluent-kafka Consumer를 지연 초기화한다."""
        if self._consumer is None:
            if Consumer is None:
                raise RuntimeError(
                    "confluent-kafka 패키지가 필요합니다. pip install confluent-kafka"
                )

            self._consumer = Consumer({
                'bootstrap.servers': self._bootstrap_servers,
                'group.id': self._group_id,
                'auto.offset.reset': 'earliest',
                'enable.auto.commit': False,
                'max.poll.interval.ms': 300000,
                'session.timeout.ms': 45000,
                'heartbeat.interval.ms': 15000,
                'fetch.min.bytes': 1024,
                'fetch.wait.max.ms': 500,
            })
            self._consumer.subscribe([self._topic])
        return self._consumer

    def _get_dlq_producer(self):
        """DLQ 프로듀서를 지연 초기화한다."""
        if self._dlq_producer is None:
            if Producer is None:
                return None
            self._dlq_producer = Producer({
                'bootstrap.servers': self._bootstrap_servers,
                'acks': 'all',
            })
        return self._dlq_producer

    def _get_hdfs_sync_producer(self):
        if self._hdfs_sync_producer is None:
            if Producer is None:
                return None
            self._hdfs_sync_producer = Producer({
                'bootstrap.servers': self._bootstrap_servers,
                'acks': 'all',
            })
        return self._hdfs_sync_producer

    def _enqueue_hdfs_sync(self, message: Dict[str, Any]) -> None:
        if not self._hdfs_sync_topic:
            return

        producer = self._get_hdfs_sync_producer()
        if producer is None:
            self.stats["hdfs_sync_failed"] += 1
            logger.warning("HDFS 동기화 프로듀서 초기화 실패")
            return

        try:
            producer.produce(
                self._hdfs_sync_topic,
                value=json.dumps(message, ensure_ascii=False).encode('utf-8'),
            )
            producer.flush(timeout=5)
            self.stats["hdfs_sync_enqueued"] += 1
        except Exception:
            self.stats["hdfs_sync_failed"] += 1
            logger.warning("HDFS 동기화 메시지 전송 실패", exc_info=True)

    def _send_to_dlq(self, message: Dict[str, Any], error_reason: str) -> None:
        """처리 실패 메시지를 DLQ로 전송한다."""
        dlq_producer = self._get_dlq_producer()
        if dlq_producer is None:
            logger.warning("DLQ 프로듀서 초기화 실패, DLQ 전송 건너뜀")
            return

        try:
            dlq_message = {
                'original_message': message,
                'error_reason': str(error_reason),
                'failed_at': datetime.now().isoformat(),
                'retry_count': message.get('_retry_count', 0),
            }
            dlq_producer.produce(
                self._dlq_topic,
                value=json.dumps(dlq_message, ensure_ascii=False).encode('utf-8'),
            )
            dlq_producer.flush(timeout=5)
            self.stats["dlq_sent"] += 1
            logger.info("DLQ 전송 완료: %s", error_reason[:100])
        except Exception as exc:
            logger.error("DLQ 전송 실패: %s", exc)

    def process_message(self, raw_message: Dict[str, Any]) -> ProcessResult:
        """메시지를 검증 후 저장소별로 처리한다."""
        result = ProcessResult(raw_message)

        try:
            message = normalize_message(raw_message)
        except MessageValidationError as exc:
            self.stats["parse_errors"] += 1
            result.drop_message = True
            result.errors.append(f"VALIDATION: {exc}")
            logger.warning("유효하지 않은 메시지 드롭: %s", exc)
            return result

        if self._pg_storage:
            try:
                db_id = self._pg_storage.save(message)
                if db_id is not None:
                    result.pg_id = db_id
                    result.pg_success = True
                    self.stats["pg_success"] += 1
                else:
                    self.stats["pg_skipped"] += 1
            except Exception as exc:
                result.errors.append(f"PG: {exc}")
                self.stats["pg_failed"] += 1
        else:
            self.stats["pg_skipped"] += 1

        # 임베딩 인리치먼트: PG 저장 성공 후 임베딩 생성 → PG UPDATE + ES 전달
        embedding = None
        if self._embedding_service and result.pg_id:
            try:
                text = self._embedding_service._prepare_text(
                    message.get("title", ""),
                    message.get("content", "") or message.get("summary", ""),
                )
                embedding = self._embedding_service.generate_embedding(text)
                if embedding:
                    self._embedding_service.save_embedding(result.pg_id, embedding)
                    self.stats["embedding_success"] += 1
                    logger.debug("임베딩 생성 성공 (id=%d)", result.pg_id)
                else:
                    self.stats["embedding_failed"] += 1
            except Exception as exc:
                result.errors.append(f"EMBEDDING: {exc}")
                self.stats["embedding_failed"] += 1
                logger.warning("임베딩 생성 실패 (id=%s): %s", result.pg_id, exc)
        else:
            self.stats["embedding_skipped"] += 1

        if self._es_storage:
            try:
                es_ok = self._es_storage.save(
                    message, db_id=result.pg_id, embedding=embedding,
                )
                result.es_success = bool(es_ok)
                if es_ok:
                    self.stats["es_success"] += 1
                else:
                    self.stats["es_failed"] += 1
            except Exception as exc:
                result.errors.append(f"ES: {exc}")
                self.stats["es_failed"] += 1
        else:
            self.stats["es_skipped"] += 1

        if self._hdfs_storage:
            try:
                hdfs_save_result = self._hdfs_storage.save(message)
                hdfs_ok = bool(hdfs_save_result)
                if isinstance(hdfs_save_result, dict):
                    hdfs_ok = bool(hdfs_save_result.get("ok"))
                    result.hdfs_collision_resolved = bool(
                        hdfs_save_result.get("collision_resolved")
                    )
                    if result.hdfs_collision_resolved:
                        self.stats["hdfs_collision_resolved"] += 1

                result.hdfs_success = hdfs_ok
                if hdfs_ok:
                    self.stats["hdfs_success"] += 1
                else:
                    self.stats["hdfs_failed"] += 1
            except Exception as exc:
                result.errors.append(f"HDFS: {exc}")
                self.stats["hdfs_failed"] += 1
        else:
            self.stats["hdfs_skipped"] += 1

        if (
            self._hdfs_storage is None
            and self._hdfs_sync_topic
            and (result.pg_success or result.es_success)
            and not result.drop_message
        ):
            self._enqueue_hdfs_sync(message)

        # 모든 저장소 실패 + 독성 메시지가 아닌 경우 DLQ 전송
        if not result.any_success and not result.drop_message and result.errors:
            self._send_to_dlq(raw_message, "; ".join(result.errors))

        return result

    def _process_polled_batch(self, consumer, items: List[Dict[str, Any]], dry_run: bool) -> None:
        """폴링된 메시지 배치를 순차 처리한다."""
        if not items:
            return

        self.stats["batch_flushes"] += 1
        for message in items:
            logger.info(
                "[%d] 수신: %s",
                self.stats["total_consumed"],
                (message.get("title") or "")[:50],
            )

            should_commit = False
            if dry_run:
                logger.info("  [DRY-RUN] %s", json.dumps(message, ensure_ascii=False)[:200])
                should_commit = True
            else:
                result = self.process_message(message)
                parts: List[str] = []
                if result.pg_success:
                    parts.append(f"PG(id={result.pg_id})")
                if result.es_success:
                    parts.append("ES")
                if result.hdfs_success:
                    if result.hdfs_collision_resolved:
                        parts.append("HDFS(collision-resolved)")
                    else:
                        parts.append("HDFS")
                if result.errors:
                    parts.append(f"오류: {', '.join(result.errors)}")
                logger.info("  결과: %s", " | ".join(parts) or "전체 스킵")

                # 정상 처리 또는 독성 메시지 드롭인 경우에만 커밋한다.
                should_commit = result.any_success or result.drop_message

            if should_commit:
                self._commit_offset(consumer)

    def run(self, max_messages: int = 0, dry_run: bool = False) -> Dict[str, int]:
        """컨슈머 루프를 실행한다."""
        logger.info(
            "Consumer 시작 (topic=%s, group=%s, max=%s, dry_run=%s)",
            self._topic,
            self._group_id,
            max_messages or "무제한",
            dry_run,
        )
        consumer = self._get_consumer()

        try:
            batch_messages: List[Dict[str, Any]] = []
            while True:
                msg = consumer.poll(timeout=10.0)

                if msg is None:
                    # 타임아웃 — 메시지 없음
                    if batch_messages:
                        self._process_polled_batch(consumer, batch_messages, dry_run)
                        batch_messages = []
                    if max_messages and self.stats["total_consumed"] > 0:
                        logger.info("폴링 타임아웃, 소비 종료")
                        break
                    continue

                if msg.error():
                    if msg.error().code() == KafkaError._PARTITION_EOF:
                        logger.debug("파티션 끝 도달: %s[%d]", msg.topic(), msg.partition())
                        if max_messages and self.stats["total_consumed"] > 0:
                            break
                        continue
                    logger.error("Kafka 오류: %s", msg.error())
                    continue

                self.stats["total_consumed"] += 1

                # 메시지 역직렬화
                try:
                    message = json.loads(msg.value().decode("utf-8"))
                except (json.JSONDecodeError, UnicodeDecodeError) as exc:
                    self.stats["parse_errors"] += 1
                    logger.warning("메시지 역직렬화 실패: %s", exc)
                    self._commit_offset(consumer)
                    if max_messages and self.stats["total_consumed"] >= max_messages:
                        break
                    continue

                if not isinstance(message, dict):
                    self.stats["parse_errors"] += 1
                    logger.warning(
                        "유효하지 않은 메시지 형식 드롭: %s", type(message).__name__
                    )
                    self._commit_offset(consumer)
                    if max_messages and self.stats["total_consumed"] >= max_messages:
                        break
                    continue

                batch_messages.append(message)
                if len(batch_messages) >= self._batch_size:
                    self._process_polled_batch(consumer, batch_messages, dry_run)
                    batch_messages = []

                if max_messages and self.stats["total_consumed"] >= max_messages:
                    if batch_messages:
                        self._process_polled_batch(consumer, batch_messages, dry_run)
                        batch_messages = []
                    logger.info("최대 처리 건수 도달 (%d건)", max_messages)
                    break

        except KeyboardInterrupt:
            if batch_messages:
                self._process_polled_batch(consumer, batch_messages, dry_run)
            logger.info("사용자 중단(Ctrl+C)")
        finally:
            self._print_stats()

        return self.stats

    def _commit_offset(self, consumer) -> None:
        """오프셋을 수동 커밋한다."""
        try:
            consumer.commit()
            self.stats["committed_offsets"] += 1
        except Exception:
            logger.warning("오프셋 커밋 실패", exc_info=True)

    def _print_stats(self) -> None:
        s = self.stats
        logger.info("\n" + "=" * 50)
        logger.info("Consumer 처리 통계")
        logger.info("=" * 50)
        logger.info("  전체 소비:      %d건", s["total_consumed"])
        logger.info("  배치 Flush:     %d회", s["batch_flushes"])
        logger.info("  PG 성공/실패:   %d / %d (스킵: %d)", s["pg_success"], s["pg_failed"], s["pg_skipped"])
        logger.info("  임베딩 성공/실패: %d / %d (스킵: %d)", s["embedding_success"], s["embedding_failed"], s["embedding_skipped"])
        logger.info("  ES 성공/실패:   %d / %d (스킵: %d)", s["es_success"], s["es_failed"], s["es_skipped"])
        logger.info("  HDFS 성공/실패: %d / %d (스킵: %d)", s["hdfs_success"], s["hdfs_failed"], s["hdfs_skipped"])
        logger.info("  HDFS 충돌회피:   %d건", s["hdfs_collision_resolved"])
        logger.info("  HDFS 동기화:    %d / %d", s["hdfs_sync_enqueued"], s["hdfs_sync_failed"])
        logger.info("  파싱 오류:      %d건", s["parse_errors"])
        logger.info("  오프셋 커밋:    %d건", s["committed_offsets"])
        logger.info("  DLQ 전송:       %d건", s["dlq_sent"])
        logger.info("=" * 50)

    def close(self) -> None:
        if self._consumer:
            self._consumer.close()
            self._consumer = None
        if self._dlq_producer:
            self._dlq_producer.flush()
            self._dlq_producer = None
        if self._hdfs_sync_producer:
            self._hdfs_sync_producer.flush()
            self._hdfs_sync_producer = None
        if self._pg_storage:
            self._pg_storage.close()
        if self._es_storage:
            self._es_storage.close()
        if self._hdfs_storage:
            self._hdfs_storage.close()
        if self._embedding_service:
            self._embedding_service.close()
        logger.info("Consumer 종료")


def main() -> None:
    """커맨드라인 엔트리포인트."""
    import config

    parser = argparse.ArgumentParser(description="Kafka 뉴스 컨슈머")
    parser.add_argument("--max-messages", type=int, default=0, help="최대 처리 건수 (0=무제한)")
    parser.add_argument("--dry-run", action="store_true", help="저장 없이 메시지만 출력")
    parser.add_argument("--skip-pg", action="store_true", help="PostgreSQL 저장 비활성화")
    parser.add_argument("--skip-es", action="store_true", help="Elasticsearch 저장 비활성화")
    parser.add_argument("--skip-hdfs", action="store_true", help="HDFS 저장 비활성화")
    parser.add_argument("--hdfs-sync-topic", type=str, default="", help="HDFS 동기화 전용 토픽")
    parser.add_argument("--group-id", type=str, default="news-processor", help="Consumer 그룹 ID")
    parser.add_argument("--batch-size", type=int, default=50, help="한 번에 처리할 메시지 배치 크기")
    args = parser.parse_args()

    db_config = {
        "host": config.DB_HOST,
        "port": config.DB_PORT,
        "name": config.DB_NAME,
        "user": config.DB_USERNAME,
        "password": config.DB_PASSWORD,
    }

    consumer = NewsConsumer(
        bootstrap_servers=config.KAFKA_BOOTSTRAP_SERVERS,
        topic=config.KAFKA_TOPIC_NEWS,
        group_id=args.group_id,
        db_config=db_config,
        es_url=config.ES_URL,
        es_index=config.ES_INDEX_NAME,
        hdfs_url=config.HDFS_URL,
        hdfs_user=config.HDFS_USER,
        skip_pg=args.skip_pg,
        skip_es=args.skip_es,
        skip_hdfs=args.skip_hdfs,
        dlq_topic=config.KAFKA_TOPIC_DLQ,
        hdfs_sync_topic=args.hdfs_sync_topic or getattr(config, "KAFKA_TOPIC_HDFS_SYNC", ""),
        gms_key=getattr(config, "GMS_KEY", ""),
        gms_model=getattr(config, "GMS_EMBEDDING_MODEL", ""),
        gms_dimensions=getattr(config, "GMS_EMBEDDING_DIMENSIONS", 0),
        gms_base_url=getattr(config, "GMS_OPENAI_BASE_URL", ""),
        batch_size=args.batch_size,
    )

    try:
        consumer.run(max_messages=args.max_messages, dry_run=args.dry_run)
    finally:
        consumer.close()


if __name__ == "__main__":
    main()
