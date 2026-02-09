"""HNSW 인덱스 최적화 마이그레이션.

pgvector embedding 컬럼에 HNSW 인덱스를 생성해 코사인 유사도 검색 성능을 개선한다.
SQLite 테스트 환경에서는 PostgreSQL 전용 SQL을 건너뛰어 마이그레이션 호환성을 보장한다.
"""

from django.db import migrations


def create_hnsw_index(apps, schema_editor):
    """PostgreSQL에서만 HNSW 인덱스를 생성한다."""
    if schema_editor.connection.vendor != "postgresql":
        return

    schema_editor.execute("DROP INDEX IF EXISTS idx_article_embedding_hnsw;")
    schema_editor.execute(
        """
        CREATE INDEX idx_article_embedding_hnsw
        ON mynews_article
        USING hnsw (embedding vector_cosine_ops)
        WITH (
            m = 24,
            ef_construction = 128
        );
        """
    )
    schema_editor.execute("ANALYZE mynews_article;")


def drop_hnsw_index(apps, schema_editor):
    """PostgreSQL에서만 HNSW 인덱스를 제거한다."""
    if schema_editor.connection.vendor != "postgresql":
        return

    schema_editor.execute("DROP INDEX IF EXISTS idx_article_embedding_hnsw;")


class Migration(migrations.Migration):

    dependencies = [
        ("articles", "0002_alter_userarticleinteraction_options_and_more"),
    ]

    operations = [
        migrations.RunPython(create_hnsw_index, drop_hnsw_index),
    ]
