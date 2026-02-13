import os
import sys
import json
import time
import argparse
import pandas as pd
from datetime import datetime, timedelta

# 프로젝트 루트 경로 설정 (모듈 import 위함).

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
from producer.rss_producer import ArticleCrawler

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
        except Exception as e:
            logger.error(f"메시지 전송 예외 발생: {e}")

    def flush(self):
        self.producer.flush()

def load_dataset(file_path, max_age_days=None, crawl_images=False, end_date=None):
    # 파일 확인
    if not os.path.exists(file_path):
        logger.error(f"파일을 찾을 수 없습니다: {file_path}")
        return

    loader = KafkaLoader(KAFKA_BOOTSTRAP_SERVERS, KAFKA_TOPIC_NEWS)
    logger.info(f"데이터셋 로딩 시작: {file_path}")

    crawler = None
    if crawl_images:
        logger.info("이미지 크롤링 활성화됨 (속도가 느려질 수 있음)")
        crawler = ArticleCrawler()

    cutoff_date = None
    if max_age_days:
        cutoff_date = datetime.now() - timedelta(days=max_age_days)
        logger.info(f"📅 날짜 필터링 활성: 최근 {max_age_days}일 이내 데이터만 전송 (기준일: {cutoff_date.strftime('%Y-%m-%d')})")

    end_date_dt = None
    if end_date:
        end_date_dt = datetime.strptime(end_date, "%Y-%m-%d")
        logger.info(f"📅 종료일 필터링: {end_date} 이전 데이터만 전송")
    
    logger.info(f"타겟 Kafka: {KAFKA_BOOTSTRAP_SERVERS}, 토픽: {KAFKA_TOPIC_NEWS}")
    
    chunk_size = 5000
    total_rows = 0
    total_sent = 0
    total_skipped = 0
    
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
            total_rows += len(chunk)
            
            # 1. 날짜 필터링 (Pandas 고속 연산)
            if cutoff_date or end_date_dt:
                # published 컬럼을 datetime으로 변환 (오류는 NaT 처리)
                chunk['published_dt'] = pd.to_datetime(chunk['published'], errors='coerce')

                original_len = len(chunk)
                # 시작일 필터
                if cutoff_date:
                    chunk = chunk[chunk['published_dt'] >= cutoff_date]
                # 종료일 필터
                if end_date_dt:
                    chunk = chunk[chunk['published_dt'] < end_date_dt]
                skipped = original_len - len(chunk)
                total_skipped += skipped

                if chunk.empty:
                    continue

            # 2. 데이터 정제 및 전송
            chunk['reporter'] = chunk['reporter'].fillna("")
            
            for _, row in chunk.iterrows():
                try:
                    raw_title = str(row['title']).strip()
                    if not raw_title:
                        continue
                    
                    raw_msg = {
                        "title": raw_title,
                        "link": str(row['link']).strip(),
                        "summary": str(row['article'])[:500] if pd.notna(row['article']) else "",
                        "content": str(row['article']) if pd.notna(row['article']) else "",
                        "published": str(row['published']),
                        "author": str(row['reporter']),
                        "source_name": str(row['company']),
                        "category": str(row['category']),
                        "image_url": "",
                        "keywords": str(row['category_str']).split(">") if pd.notna(row['category_str']) else []
                    }
                    
                    if crawler:
                        try:
                            crawled = crawler.crawl(raw_msg["link"])
                            raw_msg["image_url"] = crawled.get("image_url", "")
                        except Exception:
                            pass
                    
                    # 스키마 정규화 (필수 필드 체크 등)
                    normalized = normalize_message(raw_msg)
                    
                    # 전송
                    loader.send(normalized)
                    total_sent += 1
                    
                except Exception as e:
                    pass
            
            logger.info(f"진행 상황: 읽기 {total_rows}건 | 전송 {total_sent}건 | 필터 제외 {total_skipped}건")

    except Exception as e:
        logger.error(f"파일 읽기 중 오류: {e}")
    finally:
        logger.info("모든 데이터 전송 요청 완료. Flush 대기 중...")
        loader.flush()
        logger.info(f"작업 종료. 최종 전송: {total_sent}, 필터링 제외: {total_skipped}, 성공(ACK): {loader.success_count}, 실패: {loader.fail_count}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Dataset CSV를 Kafka로 로드합니다.")
    parser.add_argument("files", nargs="*", help="로드할 CSV 파일 경로들 (지정하지 않으면 datasets 폴더 자동 탐색)")
    parser.add_argument("--max-age-days", type=int, help="최근 N일 이내의 기사만 전송 (예: 90)")
    parser.add_argument("--crawl-images", action="store_true", help="기사 링크에서 이미지 URL을 크롤링합니다.")
    parser.add_argument("--end-date", type=str, default=None, help="이 날짜 이전 데이터만 전송 (YYYY-MM-DD, 미포함)")

    args = parser.parse_args()

    files_to_load = args.files
    if not files_to_load:
        # data-pipeline/datasets/ 폴더에서 자동으로 데이터셋 탐색
        script_dir = os.path.dirname(os.path.abspath(__file__))
        datasets_dir = os.path.join(script_dir, "..", "datasets")
        
        candidates = sorted([
            f for f in os.listdir(datasets_dir)
            if not f.startswith(".") and f != "README.md"
        ]) if os.path.isdir(datasets_dir) else []
        
        if not candidates:
            print(f"데이터셋을 찾을 수 없습니다. {datasets_dir} 폴더에 파일을 넣거나 경로를 인자로 전달하세요.")
            print(f"사용법: python producer/dataset_loader.py <파일경로1> ... [--max-age-days 90]")
            sys.exit(1)
        
        print(f"총 {len(candidates)}개 데이터셋 발견: {candidates}")
        files_to_load = [os.path.join(datasets_dir, f) for f in candidates]

    for i, fpath in enumerate(files_to_load, 1):
        fname = os.path.basename(fpath)
        print(f"\n{'='*50}")
        print(f"[{i}/{len(files_to_load)}] {fname} 처리 시작")
        if args.max_age_days:
            print(f"옵션: 최근 {args.max_age_days}일 데이터만 필터링")
        print(f"{'='*50}")
        load_dataset(fpath, max_age_days=args.max_age_days, crawl_images=args.crawl_images, end_date=args.end_date)
