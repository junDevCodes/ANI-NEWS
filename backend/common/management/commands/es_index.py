"""Elasticsearch 인덱스 관리 커맨드

사용법:
    python manage.py es_index create      # 인덱스 생성
    python manage.py es_index delete      # 인덱스 삭제
    python manage.py es_index recreate    # 삭제 후 재생성
    python manage.py es_index status      # 인덱스 상태 확인
    python manage.py es_index create --force  # 기존 인덱스 삭제 후 생성
"""

import json
import logging

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

logger = logging.getLogger("common")

# ES 뉴스 인덱스 매핑 정의 (docs/03_DATABASE_ERD.md §5 기준)
INDEX_SETTINGS = {
    "settings": {
        "number_of_shards": 1,
        "number_of_replicas": 0,
        "analysis": {
            "analyzer": {
                "nori_analyzer": {
                    "type": "custom",
                    "tokenizer": "nori_tokenizer",
                    "filter": ["nori_part_of_speech", "lowercase"],
                }
            },
            "tokenizer": {
                "nori_tokenizer": {
                    "type": "nori_tokenizer",
                    "decompound_mode": "mixed",
                }
            },
        },
    },
    "mappings": {
        "properties": {
            "id": {"type": "integer"},
            "title": {
                "type": "text",
                "analyzer": "nori_analyzer",
                "fields": {
                    "keyword": {"type": "keyword"},
                    "suggest": {
                        "type": "completion",
                        "analyzer": "nori_analyzer",
                    },
                },
            },
            "summary": {"type": "text", "analyzer": "nori_analyzer"},
            "content": {"type": "text", "analyzer": "nori_analyzer"},
            "writer": {
                "type": "text",
                "fields": {"keyword": {"type": "keyword"}},
            },
            "write_date": {
                "type": "date",
                "format": "strict_date_optional_time||yyyy-MM-dd HH:mm:ss||yyyy-MM-dd||epoch_millis",
            },
            "category_id": {"type": "integer"},
            "category_code": {"type": "keyword"},
            "category_name": {"type": "keyword"},
            "category_label": {"type": "keyword"},
            "source_id": {"type": "integer"},
            "source_name": {"type": "keyword"},
            "keywords": {"type": "keyword"},
            "url": {"type": "keyword"},
            "image_url": {"type": "keyword"},
            "view_count": {"type": "integer"},
            "like_count": {"type": "integer"},
            "created_at": {"type": "date"},
            "embedding": {
                "type": "dense_vector",
                "dims": 1536,
                "index": True,
                "similarity": "cosine",
            },
        }
    },
}


def _get_es_client():
    """Elasticsearch 클라이언트를 생성하여 반환한다."""
    try:
        from elasticsearch import Elasticsearch
    except ImportError:
        raise CommandError(
            "elasticsearch 패키지가 설치되어 있지 않습니다. "
            "'pip install elasticsearch' 실행 후 다시 시도하세요."
        )

    es_url = getattr(settings, "ES_URL", None)
    if not es_url:
        raise CommandError(
            "ES_URL 설정이 없습니다. settings 또는 환경변수를 확인하세요."
        )

    es = Elasticsearch(es_url)
    if not es.ping():
        raise CommandError(f"Elasticsearch 연결 실패: {es_url}")

    return es


def _get_index_name():
    """인덱스 이름을 반환한다."""
    return getattr(settings, "ES_INDEX_NAME", "news")


class Command(BaseCommand):
    help = "Elasticsearch 뉴스 인덱스를 관리한다 (create/delete/recreate/status)"

    def add_arguments(self, parser):
        parser.add_argument(
            "action",
            type=str,
            choices=["create", "delete", "recreate", "status"],
            help="실행할 작업 (create, delete, recreate, status)",
        )
        parser.add_argument(
            "--force",
            action="store_true",
            help="기존 인덱스가 있으면 삭제 후 재생성 (create 시 사용)",
        )
        parser.add_argument(
            "--index",
            type=str,
            default=None,
            help="인덱스 이름 (기본값: settings.ES_INDEX_NAME)",
        )

    def handle(self, *args, **options):
        action = options["action"]
        index_name = options["index"] or _get_index_name()

        es = _get_es_client()

        handler = {
            "create": self._create,
            "delete": self._delete,
            "recreate": self._recreate,
            "status": self._status,
        }

        handler[action](es, index_name, options)

    def _create(self, es, index_name, options):
        """인덱스를 생성한다."""
        exists = es.indices.exists(index=index_name)

        if exists and options["force"]:
            self.stdout.write(f"기존 인덱스 '{index_name}' 삭제 중...")
            es.indices.delete(index=index_name)
            self.stdout.write(self.style.WARNING(f"  인덱스 '{index_name}' 삭제 완료"))
        elif exists:
            raise CommandError(
                f"인덱스 '{index_name}'이 이미 존재합니다. "
                "--force 플래그를 사용하여 삭제 후 재생성하세요."
            )

        self.stdout.write(f"인덱스 '{index_name}' 생성 중...")
        es.indices.create(index=index_name, body=INDEX_SETTINGS)
        self.stdout.write(self.style.SUCCESS(f"  인덱스 '{index_name}' 생성 완료"))

    def _delete(self, es, index_name, options):
        """인덱스를 삭제한다."""
        if not es.indices.exists(index=index_name):
            self.stdout.write(
                self.style.WARNING(f"인덱스 '{index_name}'이 존재하지 않습니다.")
            )
            return

        es.indices.delete(index=index_name)
        self.stdout.write(self.style.SUCCESS(f"인덱스 '{index_name}' 삭제 완료"))

    def _recreate(self, es, index_name, options):
        """인덱스를 삭제 후 재생성한다."""
        if es.indices.exists(index=index_name):
            self.stdout.write(f"기존 인덱스 '{index_name}' 삭제 중...")
            es.indices.delete(index=index_name)
            self.stdout.write(self.style.WARNING(f"  인덱스 '{index_name}' 삭제 완료"))

        self.stdout.write(f"인덱스 '{index_name}' 생성 중...")
        es.indices.create(index=index_name, body=INDEX_SETTINGS)
        self.stdout.write(self.style.SUCCESS(f"  인덱스 '{index_name}' 재생성 완료"))

    def _status(self, es, index_name, options):
        """인덱스 상태를 출력한다."""
        if not es.indices.exists(index=index_name):
            self.stdout.write(
                self.style.WARNING(f"인덱스 '{index_name}'이 존재하지 않습니다.")
            )
            return

        # 인덱스 통계
        stats = es.indices.stats(index=index_name)
        index_stats = stats["indices"][index_name]["primaries"]

        # 인덱스 설정
        index_settings = es.indices.get_settings(index=index_name)

        # 문서 수
        doc_count = index_stats["docs"]["count"]
        store_size = index_stats["store"]["size_in_bytes"]

        self.stdout.write(f"\n{'=' * 50}")
        self.stdout.write(f"인덱스: {index_name}")
        self.stdout.write(f"{'=' * 50}")
        self.stdout.write(f"  문서 수: {doc_count:,}")
        self.stdout.write(f"  저장 크기: {store_size:,} bytes")

        # 매핑 정보
        mapping = es.indices.get_mapping(index=index_name)
        fields = mapping[index_name]["mappings"].get("properties", {})
        self.stdout.write(f"  필드 수: {len(fields)}")
        self.stdout.write(f"  필드 목록: {', '.join(sorted(fields.keys()))}")
        self.stdout.write(f"{'=' * 50}\n")
