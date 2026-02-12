import os
import sys
import json
import time
import pandas as pd
from datetime import datetime

# 프로젝트 루트 경로 설정 (모듈 import 위함)..
# dataset_loader.py 위치: data-pipeline/producer/
# common 모듈 위치:       data-pipeline/common/
current_dir = os.path.dirname(os.path.abspath(__file__))
data_pipeline_root = os.path.dirname(current_dir)  # data-pipeline/

if data_pipeline_root not in sys.path:
    sys.path.insert(0, data_pipeline_root)

# Windows 콘솔 출력 인코딩 설정
if sys.platform.startswith('win'):
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')

from common.logger import get_logger
from common.message_schema import normalize_message

try:
    from confluent_kafka import Producer
except ImportError:
    print("confluent-kafka 패키지가 필요합니다.")
    sys.exit(1)

# 설정 로드
try:
    import config
    KAFKA_BOOTSTRAP_SERVERS = config.KAFKA_BOOTSTRAP_SERVERS
    KAFKA_TOPIC_NEWS = config.KAFKA_TOPIC_NEWS
except ImportError:
    KAFKA_BOOTSTRAP_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
    KAFKA_TOPIC_NEWS = os.getenv("KAFKA_TOPIC_NEWS", "news")

logger = get_logger("dataset_loader")

class KafkaLoader:
    def __init__(self, bootstrap_servers, topic):
        self.producer = Producer({
            'bootstrap.servers': bootstrap_servers,
            'acks': 'all',
            'retries': 3,
            'linger.ms': 50,
            'compression.type': 'lz4'
        })
        self.topic = topic
        self.success_count = 0
        self.fail_count = 0

    def delivery_report(self, err, msg):
        if err is not None:
            self.fail_count += 1
            logger.error(f"전송 실패: {err}")
        else:
            self.success_count += 1
            if self.success_count % 1000 == 0:
                logger.info(f"전송 진행 중: {self.success_count}건 완료")

    def send(self, data):
        try:
            # 카테고리를 파티션 키로 사용
            key = (data.get("category") or "unknown").encode("utf-8")
            value = json.dumps(data, ensure_ascii=False).encode("utf-8")
            
            self.producer.produce(
                self.topic,
                value=value,
                key=key,
                callback=self.delivery_report
            )
            self.producer.poll(0)
        except BufferError:
            logger.warning("로컬 버퍼 가득 참, 대기 중...")
            self.producer.flush()
            self.send(data)

    def flush(self):
        self.producer.flush()

def load_dataset(file_path):
    # 파일 확인
    if not os.path.exists(file_path):
        logger.error(f"파일을 찾을 수 없습니다: {file_path}")
        return

    loader = KafkaLoader(KAFKA_BOOTSTRAP_SERVERS, KAFKA_TOPIC_NEWS)
    logger.info(f"데이터셋 로딩 시작: {file_path}")
    logger.info(f"타겟 Kafka: {KAFKA_BOOTSTRAP_SERVERS}, 토픽: {KAFKA_TOPIC_NEWS}")
    
    chunk_size = 5000
    total_processed = 0
    
    try:
        reader = pd.read_csv(
            file_path,
            sep='|',
            quotechar='"',
            chunksize=chunk_size,
            on_bad_lines='skip',
            encoding='utf-8'
        )
        
        for chunk in reader:
            chunk['reporter'] = chunk['reporter'].fillna("")
            
            for _, row in chunk.iterrows():
                try:
                    # 매핑 로직
                    raw_title = str(row['title']).strip()
                    if not raw_title:
                        continue

                    # 날짜 형식 변환 시도 (필요한 경우)
                    # 데이터셋 샘플: 2025-10-10 23:56:56 (표준 포맷과 호환됨)
                    
                    raw_msg = {
                        "title": raw_title,
                        "link": str(row['link']).strip(),
                        "summary": str(row['article'])[:500] if pd.notna(row['article']) else "",
                        "content": str(row['article']) if pd.notna(row['article']) else "",
                        "published": str(row['published']),
                        "author": str(row['reporter']),
                        "source_name": str(row['company']),
                        "category": str(row['category']),
                        "image_url": "", # DB Not Null 제약조건 대응
                        "keywords": str(row['category_str']).split(">") if pd.notna(row['category_str']) else []
                    }
                    
                    # 스키마 정규화
                    normalized = normalize_message(raw_msg)
                    
                    # 전송
                    loader.send(normalized)
                    total_processed += 1
                    
                except Exception as e:
                    # logger.debug(f"데이터 변환 실패: {e}")
                    pass
            
            logger.info(f"현재까지 {total_processed}건 처리 완료...")

    except Exception as e:
        logger.error(f"파일 읽기 중 오류: {e}")
    finally:
        logger.info("모든 데이터 전송 요청 완료. Flush 대기 중...")
        loader.flush()
        logger.info(f"작업 종료. 처리 수: {total_processed}, 성공(콜백): {loader.success_count}, 실패: {loader.fail_count}")

if __name__ == "__main__":
    if len(sys.argv) > 1:
        # CLI에서 직접 파일 경로 지정
        for f in sys.argv[1:]:
            load_dataset(f)
    else:
        # data-pipeline/datasets/ 폴더에서 자동으로 데이터셋 탐색
        script_dir = os.path.dirname(os.path.abspath(__file__))
        datasets_dir = os.path.join(script_dir, "..", "datasets")
        
        candidates = sorted([
            f for f in os.listdir(datasets_dir)
            if not f.startswith(".") and f != "README.md"
        ]) if os.path.isdir(datasets_dir) else []
        
        if not candidates:
            print(f"데이터셋을 찾을 수 없습니다. {datasets_dir} 폴더에 파일을 넣거나 경로를 인자로 전달하세요.")
            print(f"사용법: py producer/dataset_loader.py <파일경로1> <파일경로2> ...")
            sys.exit(1)
        
        print(f"총 {len(candidates)}개 데이터셋 발견: {candidates}")
        for i, fname in enumerate(candidates, 1):
            print(f"\n{'='*50}")
            print(f"[{i}/{len(candidates)}] {fname} 처리 시작")
            print(f"{'='*50}")
            load_dataset(os.path.join(datasets_dir, fname))

