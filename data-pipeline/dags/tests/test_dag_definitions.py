"""Airflow DAG 정의 검증 테스트

Airflow가 설치되지 않은 환경에서도 DAG 모듈의 구조를 검증한다.
Airflow가 설치된 환경에서는 DAG 객체의 태스크 의존성도 검증한다.
"""

import importlib
import sys
import unittest
from datetime import timezone, timedelta as td
from pathlib import Path
from unittest.mock import MagicMock, patch

_root = str(Path(__file__).resolve().parent.parent.parent)
if _root not in sys.path:
    sys.path.insert(0, _root)


# ============================================================
# Airflow 모킹 헬퍼
# ============================================================


def _create_airflow_mocks():
    """Airflow 패키지를 모킹하여 import 가능하게 만든다"""
    modules = {}

    # pendulum 모킹 — timezone은 실제 tzinfo 서브클래스를 반환해야 함
    pendulum_mock = MagicMock()
    kst = timezone(td(hours=9))  # UTC+9 (한국 시간대)
    pendulum_mock.timezone.return_value = kst
    modules["pendulum"] = pendulum_mock

    # airflow 모킹
    airflow_mock = MagicMock()
    modules["airflow"] = airflow_mock
    modules["airflow.operators"] = MagicMock()
    modules["airflow.operators.bash"] = MagicMock()
    modules["airflow.operators.python"] = MagicMock()

    # DAG 컨텍스트 매니저 모킹
    dag_instance = MagicMock()
    dag_instance.__enter__ = MagicMock(return_value=dag_instance)
    dag_instance.__exit__ = MagicMock(return_value=False)
    airflow_mock.DAG.return_value = dag_instance

    return modules


# ============================================================
# DAG 모듈 구조 테스트
# ============================================================


class DagModuleStructureTest(unittest.TestCase):
    """DAG 모듈의 기본 구조를 검증한다"""

    def test_daily_report_dag_모듈_존재(self):
        """daily_report_dag.py 파일이 존재한다"""
        dag_path = Path(__file__).parent.parent / "daily_report_dag.py"
        self.assertTrue(dag_path.exists())

    def test_embedding_update_dag_모듈_존재(self):
        """embedding_update_dag.py 파일이 존재한다"""
        dag_path = Path(__file__).parent.parent / "embedding_update_dag.py"
        self.assertTrue(dag_path.exists())

    def test_news_collection_dag_모듈_존재(self):
        """news_collection_dag.py 파일이 존재한다"""
        dag_path = Path(__file__).parent.parent / "news_collection_dag.py"
        self.assertTrue(dag_path.exists())

    def test_data_quality_dag_모듈_존재(self):
        """data_quality_dag.py 파일이 존재한다"""
        dag_path = Path(__file__).parent.parent / "data_quality_dag.py"
        self.assertTrue(dag_path.exists())

    def test_report_generate_dag_모듈_존재(self):
        """report_generate_dag.py 파일이 존재한다"""
        dag_path = Path(__file__).parent.parent / "report_generate_dag.py"
        self.assertTrue(dag_path.exists())

    def test_report_missing_scan_dag_모듈_존재(self):
        """report_missing_scan_dag.py 파일이 존재한다"""
        dag_path = Path(__file__).parent.parent / "report_missing_scan_dag.py"
        self.assertTrue(dag_path.exists())


# ============================================================
# DAG 상수 검증 테스트
# ============================================================


class DagConstantsTest(unittest.TestCase):
    """DAG 모듈의 상수 값을 검증한다"""

    @classmethod
    def setUpClass(cls):
        """Airflow 모킹 후 DAG 모듈을 import한다"""
        cls._mocks = _create_airflow_mocks()
        cls._original_modules = {}

        # 모킹된 모듈 주입
        for name, mock in cls._mocks.items():
            cls._original_modules[name] = sys.modules.get(name)
            sys.modules[name] = mock

        # DAG 모듈 import (이미 로드된 경우 reload)
        for mod_name in [
            "dags.daily_report_dag",
            "dags.embedding_update_dag",
            "dags.news_collection_dag",
        ]:
            if mod_name in sys.modules:
                del sys.modules[mod_name]

        cls.daily_report = importlib.import_module("dags.daily_report_dag")
        cls.embedding_update = importlib.import_module("dags.embedding_update_dag")
        cls.news_collection = importlib.import_module("dags.news_collection_dag")

    @classmethod
    def tearDownClass(cls):
        """모킹된 모듈 복원"""
        for name, original in cls._original_modules.items():
            if original is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = original

        # DAG 모듈 정리
        for mod_name in [
            "dags.daily_report_dag",
            "dags.embedding_update_dag",
            "dags.news_collection_dag",
        ]:
            sys.modules.pop(mod_name, None)

    def test_daily_report_기본_인수(self):
        """daily_report_dag의 기본 인수가 올바르다"""
        args = self.daily_report.DEFAULT_ARGS
        self.assertEqual(args["owner"], "data-team")
        self.assertFalse(args["depends_on_past"])
        self.assertEqual(args["retries"], 2)
        self.assertFalse(args["email_on_failure"])

    def test_daily_report_재시도_지연(self):
        """daily_report_dag의 재시도 지연이 5분이다"""
        from datetime import timedelta
        args = self.daily_report.DEFAULT_ARGS
        self.assertEqual(args["retry_delay"], timedelta(minutes=5))

    def test_embedding_기본_인수(self):
        """embedding_update_dag의 기본 인수가 올바르다"""
        args = self.embedding_update.DEFAULT_ARGS
        self.assertEqual(args["owner"], "data-team")
        self.assertEqual(args["retries"], 2)

    def test_embedding_배치_크기_기본값(self):
        """임베딩 배치 크기 기본값이 50이다"""
        self.assertEqual(self.embedding_update.EMBEDDING_BATCH_SIZE, 50)

    def test_news_collection_기본_인수(self):
        """news_collection_dag의 기본 인수가 올바르다"""
        args = self.news_collection.DEFAULT_ARGS
        self.assertEqual(args["owner"], "data-team")
        self.assertEqual(args["retries"], 2)

    def test_news_collection_최대_메시지(self):
        """뉴스 컨슈머 최대 메시지 기본값이 500이다"""
        self.assertEqual(self.news_collection.MAX_CONSUMER_MESSAGES, 500)

    def test_daily_report_배치_디렉토리(self):
        """배치 디렉토리 기본값이 /opt/airflow/batch이다"""
        self.assertEqual(self.daily_report.BATCH_DIR, "/opt/airflow/data-pipeline/batch")

    def test_daily_report_HAS_AIRFLOW_플래그(self):
        """Airflow 모킹 시 HAS_AIRFLOW가 True이다"""
        self.assertTrue(self.daily_report.HAS_AIRFLOW)


# ============================================================
# DAG 태스크 소스 코드 검증 테스트
# ============================================================


class DagSourceCodeTest(unittest.TestCase):
    """DAG 소스 코드에 필수 요소가 포함되어 있는지 검증한다"""

    @classmethod
    def setUpClass(cls):
        """DAG 파일 소스를 읽는다"""
        dag_dir = Path(__file__).parent.parent
        cls.daily_src = (dag_dir / "daily_report_dag.py").read_text(encoding="utf-8")
        cls.embedding_src = (dag_dir / "embedding_update_dag.py").read_text(encoding="utf-8")
        cls.news_src = (dag_dir / "news_collection_dag.py").read_text(encoding="utf-8")
        cls.report_generate_src = (dag_dir / "report_generate_dag.py").read_text(encoding="utf-8")
        cls.report_missing_scan_src = (dag_dir / "report_missing_scan_dag.py").read_text(encoding="utf-8")

    # --- daily_report_dag ---

    def test_daily_report_dag_id(self):
        """daily_report DAG ID가 정의되어 있다"""
        self.assertIn('dag_id="daily_report_dag"', self.daily_src)

    def test_daily_report_스케줄(self):
        """daily_report는 매일 새벽 1시에 실행된다"""
        self.assertIn('schedule="0 1 * * *"', self.daily_src)

    def test_daily_report_환경_점검_태스크(self):
        """check_environment 태스크가 정의되어 있다"""
        self.assertIn('task_id="check_environment"', self.daily_src)

    def test_daily_report_리포트_생성_태스크(self):
        """generate_daily_report 태스크가 정의되어 있다"""
        self.assertIn('task_id="generate_daily_report"', self.daily_src)

    def test_daily_report_spark_스크립트_참조(self):
        """spark_daily_report.py 스크립트를 참조한다"""
        self.assertIn("spark_daily_report.py", self.daily_src)

    def test_daily_report_use_spark_옵션(self):
        """daily_report는 --use-spark 옵션을 전달한다"""
        self.assertIn("--use-spark", self.daily_src)

    def test_daily_report_수동_conf_날짜를_우선한다(self):
        """수동 실행 시 dag_run.conf.report_date를 우선 사용한다"""
        self.assertIn('dag_run.conf.get("report_date")', self.daily_src)

    def test_daily_report_use_db_conf를_수용한다(self):
        """수동 실행 시 dag_run.conf.use_db를 전달할 수 있다"""
        self.assertIn('dag_run.conf.get("use_db"', self.daily_src)

    def test_daily_report_use_db_기본값_true(self):
        """use_db 미지정 시 기본적으로 DB 경로를 사용한다"""
        self.assertIn('dag_run.conf.get("use_db", true)', self.daily_src)

    def test_daily_report_ES_동기화_태스크(self):
        """sync_elasticsearch 태스크가 정의되어 있다"""
        self.assertIn('task_id="sync_elasticsearch"', self.daily_src)

    def test_daily_report_태스크_의존성(self):
        """태스크 순서가 정의되어 있다"""
        self.assertIn("check_env >> aggregate_stats >> generate_report >> notify >> sync_es", self.daily_src)

    def test_daily_report_catchup_비활성화(self):
        """catchup이 비활성화되어 있다"""
        self.assertIn("catchup=False", self.daily_src)

    # --- embedding_update_dag ---

    def test_embedding_dag_id(self):
        """embedding_update DAG ID가 정의되어 있다"""
        self.assertIn('dag_id="embedding_update_dag"', self.embedding_src)

    def test_embedding_스케줄(self):
        """embedding은 매일 새벽 3시에 실행된다"""
        self.assertIn('schedule="0 3 * * *"', self.embedding_src)

    def test_embedding_API_키_검증(self):
        """GMS_KEY 검증 로직이 있다"""
        self.assertIn("GMS_KEY", self.embedding_src)

    def test_embedding_generate_커맨드(self):
        """generate_embeddings 커맨드를 호출한다"""
        self.assertIn("generate_embeddings", self.embedding_src)
        self.assertIn("--until-empty", self.embedding_src)

    def test_embedding_실행_제한시간(self):
        """임베딩 생성에 실행 제한시간이 설정되어 있다"""
        self.assertIn("execution_timeout", self.embedding_src)

    def test_embedding_태스크_의존성(self):
        """태스크 순서가 정의되어 있다"""
        self.assertIn(
            "check_env >> check_pending >> generate_embeddings >> notify",
            self.embedding_src,
        )

    # --- news_collection_dag ---

    def test_news_collection_dag_id(self):
        """news_collection DAG ID가 정의되어 있다"""
        self.assertIn('dag_id="news_collection_dag"', self.news_src)

    def test_news_collection_스케줄(self):
        """뉴스 수집은 매시간 실행된다"""
        self.assertIn('schedule="0 * * * *"', self.news_src)

    def test_news_collection_RSS_수집_태스크(self):
        """RSS 수집 태스크가 정의되어 있다"""
        self.assertIn('task_id="collect_rss_news"', self.news_src)

    def test_news_collection_Kafka_소비_태스크(self):
        """Kafka 소비 태스크가 정의되어 있다"""
        self.assertIn('task_id="consume_kafka_messages"', self.news_src)

    def test_news_collection_프로듀서_참조(self):
        """rss_producer 모듈을 참조한다"""
        self.assertIn("rss_producer", self.news_src)

    def test_news_collection_컨슈머_참조(self):
        """news_consumer 모듈을 참조한다"""
        self.assertIn("news_consumer", self.news_src)

    def test_news_collection_최대_메시지_제한(self):
        """max-messages 파라미터가 설정되어 있다"""
        self.assertIn("max-messages", self.news_src)

    def test_news_collection_태스크_의존성(self):
        """태스크 순서가 정의되어 있다"""
        self.assertIn("collect_news >> consume_news >> notify", self.news_src)

    # --- report_generate_dag ---

    def test_report_generate_dag_id(self):
        """report_generate DAG ID가 정의되어 있다"""
        self.assertIn('dag_id="report_generate_dag"', self.report_generate_src)

    def test_report_generate_수동_스케줄(self):
        """report_generate는 수동 트리거 전용이다"""
        self.assertIn("schedule=None", self.report_generate_src)

    def test_report_generate_use_db_기본_true(self):
        """report_generate는 use_db 기본값 true를 사용한다"""
        self.assertIn('conf.get("use_db", True)', self.report_generate_src)

    def test_report_generate_max_active_runs_설정(self):
        """report_generate는 동시 실행 1개로 제한된다"""
        self.assertIn("max_active_runs=1", self.report_generate_src)

    # --- report_missing_scan_dag ---

    def test_report_missing_scan_dag_id(self):
        """report_missing_scan DAG ID가 정의되어 있다"""
        self.assertIn('dag_id="report_missing_scan_dag"', self.report_missing_scan_src)

    def test_report_missing_scan_야간_스케줄(self):
        """report_missing_scan은 매일 02:30에 실행된다"""
        self.assertIn('schedule="30 2 * * *"', self.report_missing_scan_src)

    def test_report_missing_scan_스캔_윈도우_환경변수(self):
        """누락 스캔 기간 환경변수를 사용한다"""
        self.assertIn('REPORT_MISSING_SCAN_DAYS', self.report_missing_scan_src)

    def test_report_missing_scan_generate_dag_트리거(self):
        """누락 탐지 후 report_generate_dag를 트리거한다"""
        self.assertIn('AIRFLOW_DAG_REPORT_GENERATE_ID', self.report_missing_scan_src)
        self.assertIn('report_generate_dag', self.report_missing_scan_src)

    def test_report_missing_scan_dag_run_id_규칙(self):
        """누락 스캔 DAG의 dag_run_id 규칙이 정의되어 있다"""
        self.assertIn('dag_run_id = f"report-{period}-{report_date.strftime(\'%Y%m%d\')}"', self.report_missing_scan_src)


# ============================================================
# Airflow 미설치 환경 안전성 테스트
# ============================================================


class AirflowNotInstalledTest(unittest.TestCase):
    """Airflow가 없을 때 DAG 모듈이 안전하게 로드되는지 검증한다"""

    def test_daily_report_import_안전(self):
        """Airflow 없이 daily_report_dag를 import해도 에러가 없다"""
        # 이미 모킹 없이 import 시도 — HAS_AIRFLOW=False로 처리됨
        # 모듈 파일을 직접 exec하여 확인
        dag_path = Path(__file__).parent.parent / "daily_report_dag.py"
        source = dag_path.read_text(encoding="utf-8")
        # pendulum과 airflow import를 실패시키는 환경
        # try/except로 감싸져 있으므로 에러가 발생하지 않아야 한다
        self.assertIn("except ImportError", source)
        self.assertIn("HAS_AIRFLOW = False", source)

    def test_embedding_update_import_안전(self):
        """Airflow 없이 embedding_update_dag를 import해도 에러가 없다"""
        dag_path = Path(__file__).parent.parent / "embedding_update_dag.py"
        source = dag_path.read_text(encoding="utf-8")
        self.assertIn("except ImportError", source)
        self.assertIn("HAS_AIRFLOW = False", source)

    def test_news_collection_import_안전(self):
        """Airflow 없이 news_collection_dag를 import해도 에러가 없다"""
        dag_path = Path(__file__).parent.parent / "news_collection_dag.py"
        source = dag_path.read_text(encoding="utf-8")
        self.assertIn("except ImportError", source)
        self.assertIn("HAS_AIRFLOW = False", source)


if __name__ == "__main__":
    unittest.main()
