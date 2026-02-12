"""뉴스 컨슈머 단위 테스트."""

import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock

_root = str(Path(__file__).resolve().parent.parent.parent)
if _root not in sys.path:
    sys.path.insert(0, _root)

from consumer.news_consumer import NewsConsumer, ProcessResult


class ProcessResultTest(unittest.TestCase):
    """처리 결과 모델 테스트."""

    def test_초기_상태는_성공_아님(self):
        result = ProcessResult({"title": "테스트"})
        self.assertFalse(result.any_success)
        self.assertFalse(result.all_success)

    def test_일부_성공(self):
        result = ProcessResult({"title": "테스트"})
        result.pg_success = True
        self.assertTrue(result.any_success)
        self.assertFalse(result.all_success)

    def test_전체_성공(self):
        result = ProcessResult({"title": "테스트"})
        result.pg_success = True
        result.es_success = True
        result.hdfs_success = True
        self.assertTrue(result.all_success)


class NewsConsumerTest(unittest.TestCase):
    """뉴스 컨슈머 테스트."""

    def _make_message(self, title="테스트 뉴스", link="https://test.com/1"):
        return {
            "title": title,
            "link": link,
            "summary": "테스트 요약",
            "published": "2026-02-06T10:00:00",
            "author": "테스터",
            "category": "IT_science",
            "source_name": "테스트 매체",
            "content": "테스트 본문",
        }

    def test_모든_저장소_스킵(self):
        consumer = NewsConsumer(skip_pg=True, skip_es=True, skip_hdfs=True)
        result = consumer.process_message(self._make_message())
        self.assertFalse(result.any_success)
        self.assertEqual(consumer.stats["pg_skipped"], 1)
        self.assertEqual(consumer.stats["es_skipped"], 1)
        self.assertEqual(consumer.stats["hdfs_skipped"], 1)

    def test_PG_저장_성공(self):
        consumer = NewsConsumer(skip_pg=False, skip_es=True, skip_hdfs=True, db_config={"host": "localhost"})
        consumer._pg_storage.save = MagicMock(return_value=42)

        result = consumer.process_message(self._make_message())

        self.assertTrue(result.pg_success)
        self.assertEqual(result.pg_id, 42)
        self.assertEqual(consumer.stats["pg_success"], 1)

    def test_PG_중복_스킵(self):
        consumer = NewsConsumer(skip_pg=False, skip_es=True, skip_hdfs=True, db_config={"host": "localhost"})
        consumer._pg_storage.save = MagicMock(return_value=None)

        result = consumer.process_message(self._make_message())

        self.assertFalse(result.pg_success)
        self.assertEqual(consumer.stats["pg_skipped"], 1)

    def test_검증_실패_메시지_드롭(self):
        consumer = NewsConsumer(skip_pg=False, skip_es=False, skip_hdfs=False, db_config={"host": "localhost"})
        consumer._pg_storage.save = MagicMock()
        consumer._es_storage.save = MagicMock()
        consumer._hdfs_storage.save = MagicMock()

        result = consumer.process_message({"title": "링크 없음"})

        self.assertTrue(result.drop_message)
        self.assertFalse(result.any_success)
        self.assertEqual(consumer.stats["parse_errors"], 1)
        consumer._pg_storage.save.assert_not_called()
        consumer._es_storage.save.assert_not_called()
        consumer._hdfs_storage.save.assert_not_called()

    def test_PG_실패여도_ES_진행(self):
        consumer = NewsConsumer(skip_pg=False, skip_es=False, skip_hdfs=True, db_config={"host": "localhost"})
        consumer._pg_storage.save = MagicMock(side_effect=Exception("DB 연결 실패"))
        consumer._es_storage.save = MagicMock(return_value=True)

        result = consumer.process_message(self._make_message())

        self.assertFalse(result.pg_success)
        self.assertTrue(result.es_success)
        self.assertIn("PG:", result.errors[0])
        self.assertEqual(consumer.stats["pg_failed"], 1)
        self.assertEqual(consumer.stats["es_success"], 1)

    def test_ES_실패여도_HDFS_진행(self):
        consumer = NewsConsumer(skip_pg=True, skip_es=False, skip_hdfs=False)
        consumer._es_storage.save = MagicMock(side_effect=Exception("ES 다운"))
        consumer._hdfs_storage.save = MagicMock(return_value=True)

        result = consumer.process_message(self._make_message())

        self.assertFalse(result.es_success)
        self.assertTrue(result.hdfs_success)
        self.assertEqual(consumer.stats["es_failed"], 1)
        self.assertEqual(consumer.stats["hdfs_success"], 1)

    def test_카테고리_정규화_코드가_ES로_전달됨(self):
        consumer = NewsConsumer(skip_pg=True, skip_es=False, skip_hdfs=True)
        consumer._es_storage.save = MagicMock(return_value=True)

        msg = self._make_message()
        msg["category"] = "증권"
        result = consumer.process_message(msg)

        self.assertTrue(result.es_success)
        saved_msg = consumer._es_storage.save.call_args[0][0]
        self.assertEqual(saved_msg["category"], "economy")
        self.assertEqual(saved_msg["category_label"], "경제")

    def test_HDFS_충돌회피_카운트_증가(self):
        consumer = NewsConsumer(skip_pg=True, skip_es=True, skip_hdfs=False)
        consumer._hdfs_storage.save = MagicMock(
            return_value={
                "ok": True,
                "collision_resolved": True,
                "path": "/user/news/realtime/file.json",
                "file_id": "abc12345",
            }
        )

        result = consumer.process_message(self._make_message())

        self.assertTrue(result.hdfs_success)
        self.assertTrue(result.hdfs_collision_resolved)
        self.assertEqual(consumer.stats["hdfs_success"], 1)
        self.assertEqual(consumer.stats["hdfs_collision_resolved"], 1)

    def test_HDFS_비활성화시_동기화_토픽으로_전달(self):
        consumer = NewsConsumer(
            skip_pg=False,
            skip_es=True,
            skip_hdfs=True,
            db_config={"host": "localhost"},
            hdfs_sync_topic="news.hdfs-sync",
        )
        consumer._pg_storage.save = MagicMock(return_value=7)
        consumer._hdfs_sync_producer = MagicMock()

        result = consumer.process_message(self._make_message())

        self.assertTrue(result.pg_success)
        consumer._hdfs_sync_producer.produce.assert_called_once()
        consumer._hdfs_sync_producer.flush.assert_called_once()
        self.assertEqual(consumer.stats["hdfs_sync_enqueued"], 1)
        self.assertEqual(consumer.stats["hdfs_sync_failed"], 0)

    def test_HDFS_활성화시_동기화_토픽_전달하지_않음(self):
        consumer = NewsConsumer(
            skip_pg=False,
            skip_es=True,
            skip_hdfs=False,
            db_config={"host": "localhost"},
            hdfs_sync_topic="news.hdfs-sync",
        )
        consumer._pg_storage.save = MagicMock(return_value=8)
        consumer._hdfs_storage.save = MagicMock(return_value=True)
        consumer._hdfs_sync_producer = MagicMock()

        result = consumer.process_message(self._make_message())

        self.assertTrue(result.pg_success)
        self.assertTrue(result.hdfs_success)
        consumer._hdfs_sync_producer.produce.assert_not_called()
        self.assertEqual(consumer.stats["hdfs_sync_enqueued"], 0)

    def test_저장_성공이_없으면_동기화_토픽_전달하지_않음(self):
        consumer = NewsConsumer(
            skip_pg=True,
            skip_es=True,
            skip_hdfs=True,
            hdfs_sync_topic="news.hdfs-sync",
        )
        consumer._hdfs_sync_producer = MagicMock()

        result = consumer.process_message(self._make_message())

        self.assertFalse(result.any_success)
        consumer._hdfs_sync_producer.produce.assert_not_called()
        self.assertEqual(consumer.stats["hdfs_sync_enqueued"], 0)

    def test_전체_저장소_성공(self):
        consumer = NewsConsumer(skip_pg=False, skip_es=False, skip_hdfs=False, db_config={"host": "localhost"})
        consumer._pg_storage.save = MagicMock(return_value=1)
        consumer._es_storage.save = MagicMock(return_value=True)
        consumer._hdfs_storage.save = MagicMock(return_value=True)

        result = consumer.process_message(self._make_message())

        self.assertTrue(result.all_success)
        self.assertEqual(consumer.stats["pg_success"], 1)
        self.assertEqual(consumer.stats["es_success"], 1)
        self.assertEqual(consumer.stats["hdfs_success"], 1)

    def _make_kafka_msg(self, message_dict):
        """confluent-kafka 메시지 객체를 모킹한다."""
        import json

        mock_msg = MagicMock()
        mock_msg.error.return_value = None
        mock_msg.value.return_value = json.dumps(message_dict, ensure_ascii=False).encode("utf-8")
        mock_msg.topic.return_value = "news"
        mock_msg.partition.return_value = 0
        mock_msg.offset.return_value = 0
        return mock_msg

    def test_run_성공시_오프셋_커밋(self):
        consumer = NewsConsumer(skip_pg=False, skip_es=True, skip_hdfs=True, db_config={"host": "localhost"})
        consumer._pg_storage.save = MagicMock(return_value=1)

        mock_consumer = MagicMock()
        kafka_msg = self._make_kafka_msg(self._make_message())
        # poll: 첫 번째 호출에 메시지, 두 번째에 None (종료)
        mock_consumer.poll.side_effect = [kafka_msg, None]
        consumer._get_consumer = MagicMock(return_value=mock_consumer)

        consumer.run(max_messages=1)

        mock_consumer.commit.assert_called_once()
        self.assertEqual(consumer.stats["committed_offsets"], 1)

    def test_run_유효성오류시_오프셋_커밋(self):
        consumer = NewsConsumer(skip_pg=True, skip_es=True, skip_hdfs=True)

        mock_consumer = MagicMock()
        kafka_msg = self._make_kafka_msg({"title": "링크 없음"})
        mock_consumer.poll.side_effect = [kafka_msg, None]
        consumer._get_consumer = MagicMock(return_value=mock_consumer)

        consumer.run(max_messages=1)

        mock_consumer.commit.assert_called_once()
        self.assertEqual(consumer.stats["parse_errors"], 1)

    def test_run_전체저장실패시_오프셋_미커밋(self):
        consumer = NewsConsumer(skip_pg=False, skip_es=True, skip_hdfs=True, db_config={"host": "localhost"})
        consumer._pg_storage.save = MagicMock(side_effect=Exception("DB down"))
        # DLQ 프로듀서도 모킹 (전체 실패 시 DLQ 전송 시도)
        consumer._dlq_producer = MagicMock()

        mock_consumer = MagicMock()
        kafka_msg = self._make_kafka_msg(self._make_message())
        mock_consumer.poll.side_effect = [kafka_msg, None]
        consumer._get_consumer = MagicMock(return_value=mock_consumer)

        consumer.run(max_messages=1)

        mock_consumer.commit.assert_not_called()
        self.assertEqual(consumer.stats["pg_failed"], 1)

    def test_run_배치크기만큼_묶어서_flush한다(self):
        consumer = NewsConsumer(
            skip_pg=False,
            skip_es=True,
            skip_hdfs=True,
            db_config={"host": "localhost"},
            batch_size=2,
        )
        consumer._pg_storage.save = MagicMock(return_value=1)

        mock_consumer = MagicMock()
        msg1 = self._make_kafka_msg(self._make_message(title="테스트1", link="https://test.com/1"))
        msg2 = self._make_kafka_msg(self._make_message(title="테스트2", link="https://test.com/2"))
        mock_consumer.poll.side_effect = [msg1, msg2, None]
        consumer._get_consumer = MagicMock(return_value=mock_consumer)

        consumer.run(max_messages=2)

        self.assertEqual(consumer.stats["batch_flushes"], 1)
        self.assertEqual(mock_consumer.commit.call_count, 2)

    def test_close_호출(self):
        consumer = NewsConsumer(skip_pg=False, skip_es=False, skip_hdfs=False, db_config={"host": "localhost"})
        consumer._pg_storage.close = MagicMock()
        consumer._es_storage.close = MagicMock()
        consumer._hdfs_storage.close = MagicMock()

        consumer.close()

        consumer._pg_storage.close.assert_called_once()
        consumer._es_storage.close.assert_called_once()
        consumer._hdfs_storage.close.assert_called_once()


class EmbeddingEnrichmentTest(unittest.TestCase):
    """임베딩 인리치먼트 통합 테스트."""

    def _make_message(self, title="AI 반도체 뉴스", link="https://test.com/emb1"):
        return {
            "title": title,
            "link": link,
            "summary": "AI 반도체 관련 테스트 요약",
            "published": "2026-02-06T10:00:00",
            "author": "테스터",
            "category": "IT_science",
            "source_name": "테스트 매체",
            "content": "AI 반도체 기술의 발전에 대한 본문입니다.",
        }

    def _make_consumer_with_embedding(self):
        """임베딩 서비스가 주입된 컨슈머를 생성한다."""
        consumer = NewsConsumer(
            skip_pg=False, skip_es=False, skip_hdfs=True,
            db_config={"host": "localhost"},
        )
        # 임베딩 서비스 직접 주입 (GMS_KEY 없이 테스트용)
        mock_emb_service = MagicMock()
        mock_emb_service._prepare_text.return_value = "AI 반도체 뉴스\nAI 반도체 뉴스\n\n본문"
        mock_emb_service.generate_embedding.return_value = [0.1] * 1536
        mock_emb_service.save_embedding.return_value = True
        consumer._embedding_service = mock_emb_service
        return consumer, mock_emb_service

    def test_임베딩_인리치먼트_성공시_PG와_ES에_전달(self):
        """PG 저장 성공 후 임베딩을 생성하여 PG UPDATE + ES 문서에 포함한다."""
        consumer, mock_emb = self._make_consumer_with_embedding()
        consumer._pg_storage.save = MagicMock(return_value=42)
        consumer._es_storage.save = MagicMock(return_value=True)

        result = consumer.process_message(self._make_message())

        # PG 저장 성공
        self.assertTrue(result.pg_success)
        self.assertEqual(42, result.pg_id)

        # 임베딩 생성 및 PG 저장 호출 확인
        mock_emb._prepare_text.assert_called_once()
        mock_emb.generate_embedding.assert_called_once()
        mock_emb.save_embedding.assert_called_once_with(42, [0.1] * 1536)
        self.assertEqual(1, consumer.stats["embedding_success"])

        # ES 저장에 임베딩 전달 확인
        es_call_kwargs = consumer._es_storage.save.call_args
        self.assertEqual([0.1] * 1536, es_call_kwargs.kwargs.get("embedding"))

    def test_임베딩_실패해도_ES_저장은_진행(self):
        """임베딩 생성 실패 시에도 ES 저장은 정상 진행되어야 한다."""
        consumer, mock_emb = self._make_consumer_with_embedding()
        consumer._pg_storage.save = MagicMock(return_value=42)
        consumer._es_storage.save = MagicMock(return_value=True)
        mock_emb.generate_embedding.side_effect = RuntimeError("GMS 타임아웃")

        result = consumer.process_message(self._make_message())

        # PG 성공, 임베딩 실패, ES 성공
        self.assertTrue(result.pg_success)
        self.assertTrue(result.es_success)
        self.assertEqual(1, consumer.stats["embedding_failed"])
        self.assertEqual(1, consumer.stats["es_success"])
        # ES에 embedding=None 전달
        es_call_kwargs = consumer._es_storage.save.call_args
        self.assertIsNone(es_call_kwargs.kwargs.get("embedding"))

    def test_임베딩_None_반환시_실패_카운트(self):
        """임베딩 서비스가 None 반환 시 실패로 카운트한다."""
        consumer, mock_emb = self._make_consumer_with_embedding()
        consumer._pg_storage.save = MagicMock(return_value=42)
        consumer._es_storage.save = MagicMock(return_value=True)
        mock_emb.generate_embedding.return_value = None

        result = consumer.process_message(self._make_message())

        self.assertEqual(1, consumer.stats["embedding_failed"])
        # ES는 embedding=None으로 정상 저장
        self.assertTrue(result.es_success)

    def test_GMS_KEY_없으면_임베딩_스킵(self):
        """GMS_KEY가 없으면 임베딩을 건너뛰고 embedding_skipped 카운트 증가."""
        consumer = NewsConsumer(
            skip_pg=False, skip_es=False, skip_hdfs=True,
            db_config={"host": "localhost"},
            # gms_key 미제공 → _embedding_service = None
        )
        consumer._pg_storage.save = MagicMock(return_value=42)
        consumer._es_storage.save = MagicMock(return_value=True)

        result = consumer.process_message(self._make_message())

        self.assertIsNone(consumer._embedding_service)
        self.assertEqual(1, consumer.stats["embedding_skipped"])
        # ES는 embedding 없이 저장
        es_call_kwargs = consumer._es_storage.save.call_args
        self.assertIsNone(es_call_kwargs.kwargs.get("embedding"))

    def test_PG_실패시_임베딩_스킵(self):
        """PG 저장 실패(pg_id 없음) 시 임베딩 생성을 건너뛴다."""
        consumer, mock_emb = self._make_consumer_with_embedding()
        consumer._pg_storage.save = MagicMock(side_effect=Exception("DB down"))
        consumer._es_storage.save = MagicMock(return_value=True)

        result = consumer.process_message(self._make_message())

        # PG 실패 → pg_id None → 임베딩 스킵
        self.assertFalse(result.pg_success)
        self.assertIsNone(result.pg_id)
        mock_emb.generate_embedding.assert_not_called()
        self.assertEqual(1, consumer.stats["embedding_skipped"])

    def test_임베딩_서비스_close_호출(self):
        """close() 시 임베딩 서비스도 함께 닫아야 한다."""
        consumer, mock_emb = self._make_consumer_with_embedding()
        consumer._pg_storage.close = MagicMock()
        consumer._es_storage.close = MagicMock()

        consumer.close()

        mock_emb.close.assert_called_once()

    def test_임베딩_벡터가_ES_doc에_실제_포함되는지_확인(self):
        """ES save 호출 시 embedding 키워드 인자로 벡터가 전달되는지 검증."""
        consumer, mock_emb = self._make_consumer_with_embedding()
        consumer._pg_storage.save = MagicMock(return_value=99)
        consumer._es_storage.save = MagicMock(return_value=True)

        expected_embedding = [0.1] * 1536
        consumer.process_message(self._make_message())

        # es_storage.save() 호출 시 embedding 키워드 인자 검증
        call_args = consumer._es_storage.save.call_args
        self.assertEqual(expected_embedding, call_args.kwargs["embedding"])
        # db_id도 전달 검증
        self.assertEqual(99, call_args.kwargs["db_id"])


if __name__ == "__main__":
    unittest.main()
