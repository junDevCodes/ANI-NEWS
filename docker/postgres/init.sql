-- ============================================================
-- PostgreSQL 초기화 스크립트
-- pgvector, pg_trgm 확장 활성화
-- Django 마이그레이션이 테이블을 생성하므로 extension만 담당
-- ============================================================

CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pg_trgm;
