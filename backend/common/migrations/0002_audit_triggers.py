"""감사 로깅 트리거 마이그레이션

mynews_article, accounts_user, mynews_userarticleinteraction 테이블에
INSERT/UPDATE/DELETE 트리거를 설치하여 mynews_auditlog에 자동 기록한다.

참고: SQLite에서는 PostgreSQL 함수/트리거를 지원하지 않으므로
      RunSQL의 state_operations를 사용하지 않고 조건 분기한다.
"""

from django.db import migrations


# PostgreSQL에서만 동작하는 트리거 함수
FORWARD_SQL = """
-- ============================================================
-- 감사 로깅 트리거 함수 (범용)
-- ============================================================

CREATE OR REPLACE FUNCTION audit_log_trigger_fn()
RETURNS TRIGGER AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        INSERT INTO mynews_auditlog
            (table_name, record_id, action, old_data, new_data, created_at)
        VALUES
            (TG_TABLE_NAME, NEW.id, 'INSERT', NULL, row_to_json(NEW)::jsonb, NOW());
        RETURN NEW;

    ELSIF TG_OP = 'UPDATE' THEN
        INSERT INTO mynews_auditlog
            (table_name, record_id, action, old_data, new_data, created_at)
        VALUES
            (TG_TABLE_NAME, NEW.id, 'UPDATE', row_to_json(OLD)::jsonb, row_to_json(NEW)::jsonb, NOW());
        RETURN NEW;

    ELSIF TG_OP = 'DELETE' THEN
        INSERT INTO mynews_auditlog
            (table_name, record_id, action, old_data, new_data, created_at)
        VALUES
            (TG_TABLE_NAME, OLD.id, 'DELETE', row_to_json(OLD)::jsonb, NULL, NOW());
        RETURN OLD;
    END IF;

    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

-- ============================================================
-- 트리거 설치: mynews_article
-- ============================================================

DROP TRIGGER IF EXISTS article_audit_trigger ON mynews_article;
CREATE TRIGGER article_audit_trigger
    AFTER INSERT OR UPDATE OR DELETE ON mynews_article
    FOR EACH ROW EXECUTE FUNCTION audit_log_trigger_fn();

-- ============================================================
-- 트리거 설치: accounts_user
-- ============================================================

DROP TRIGGER IF EXISTS user_audit_trigger ON auth_user;
CREATE TRIGGER user_audit_trigger
    AFTER INSERT OR UPDATE OR DELETE ON auth_user
    FOR EACH ROW EXECUTE FUNCTION audit_log_trigger_fn();

-- ============================================================
-- 트리거 설치: mynews_userarticleinteraction
-- ============================================================

DROP TRIGGER IF EXISTS interaction_audit_trigger ON mynews_userarticleinteraction;
CREATE TRIGGER interaction_audit_trigger
    AFTER INSERT OR UPDATE OR DELETE ON mynews_userarticleinteraction
    FOR EACH ROW EXECUTE FUNCTION audit_log_trigger_fn();
"""

REVERSE_SQL = """
DROP TRIGGER IF EXISTS article_audit_trigger ON mynews_article;
DROP TRIGGER IF EXISTS user_audit_trigger ON auth_user;
DROP TRIGGER IF EXISTS interaction_audit_trigger ON mynews_userarticleinteraction;
DROP FUNCTION IF EXISTS audit_log_trigger_fn();
"""


def apply_triggers(apps, schema_editor):
    """PostgreSQL에서만 트리거를 설치한다."""
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute(FORWARD_SQL)


def remove_triggers(apps, schema_editor):
    """트리거를 제거한다."""
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute(REVERSE_SQL)


class Migration(migrations.Migration):

    dependencies = [
        ("common", "0001_initial"),
        ("accounts", "0001_initial"),
        ("articles", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(apply_triggers, remove_triggers),
    ]
