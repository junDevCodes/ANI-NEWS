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

    def test_close_호출(self):
        consumer = NewsConsumer(skip_pg=False, skip_es=False, skip_hdfs=False, db_config={"host": "localhost"})
        consumer._pg_storage.close = MagicMock()
        consumer._es_storage.close = MagicMock()
        consumer._hdfs_storage.close = MagicMock()

        consumer.close()

        consumer._pg_storage.close.assert_called_once()
        consumer._es_storage.close.assert_called_once()
        consumer._hdfs_storage.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
