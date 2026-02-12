"""PostgreSQL 저장 백엔드.

Kafka에서 전달된 뉴스 메시지를 PostgreSQL 스키마에 맞춰 저장한다.
"""

from __future__ import annotations

import sys
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

_root = str(Path(__file__).resolve().parent.parent.parent)
if _root not in sys.path:
    sys.path.insert(0, _root)

from common.logger import get_logger
from common.category_mapping import category_code_candidates, normalize_category
from common.url_utils import canonicalize_url

logger = get_logger("pg_storage")


class PostgreSQLStorage:
    """PostgreSQL 기사 저장 클래스."""

    def __init__(self, db_config: Dict[str, Any]):
        self._db_config = db_config
        self._conn = None

    def _get_connection(self):
        if self._conn is None or self._conn.closed:
            try:
                import psycopg2
            except ImportError as exc:
                raise RuntimeError("psycopg2 패키지가 필요합니다. pip install psycopg2-binary") from exc

            self._conn = psycopg2.connect(
                host=self._db_config.get("host", "localhost"),
                port=self._db_config.get("port", "5432"),
                database=self._db_config.get("name", "custom_news"),
                user=self._db_config.get("user", "ssafy"),
                password=self._db_config.get("password", "ssafy"),
            )
            self._conn.autocommit = True
        return self._conn

    def save(self, message: Dict[str, Any]) -> Optional[int]:
        """뉴스 메시지를 저장하고 article id를 반환한다."""
        conn = self._get_connection()
        cursor = conn.cursor()

        try:
            write_date = self._parse_write_date(message.get("published"))
            summary = (message.get("summary") or "")[:500]
            content = (message.get("content") or summary)[:20000]
            link = (message.get("link") or "")[:500]
            canonical_url = (message.get("canonical_url") or "").strip()
            if not canonical_url:
                canonical_url = canonicalize_url(link) or link
            message["canonical_url"] = canonical_url

            # 카테고리 ID 해결 (없으면 others로 fallback)
            raw_category = message.get("category", "").strip()
            if not raw_category:
                raw_category = "others"
            
            category_id = self._resolve_category_id(cursor, raw_category)

            # 메시지 객체 업데이트 (ES 등 후속 저장소에서 사용 가능하도록)
            message["category_id"] = category_id
            message["category"] = raw_category # 원본 카테고리 전달

            source_id = self._resolve_source_id(
                cursor,
                source_name=message.get("source_name", ""),
                link=message.get("link", ""),
            )

            cursor.execute(
                """
                INSERT INTO mynews_article
                    (
                        source_id,
                        category_id,
                        title,
                        summary,
                        writer,
                        write_date,
                        content,
                        url,
                        canonical_url,
                        image_url,
                        view_count,
                        like_count,
                        created_at,
                        updated_at
                    )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 0, 0, NOW(), NOW())
                ON CONFLICT (canonical_url) DO NOTHING
                RETURNING id;
                """,
                (
                    message.get("source_id") or source_id,
                    category_id,
                    (message.get("title") or "")[:300],
                    summary,
                    (message.get("author") or "")[:255],
                    write_date,
                    content,
                    link,
                    canonical_url[:700],
                    (message.get("image_url") or "")[:500],
                ),
            )
            result = cursor.fetchone()
            if not result:
                # 중복 canonical URL → 기존 article ID 조회 (ES/HDFS upsert용)
                cursor.execute(
                    "SELECT id FROM mynews_article WHERE canonical_url = %s",
                    (canonical_url[:700],),
                )
                existing = cursor.fetchone()
                if existing:
                    db_id = int(existing[0])
                    if category_id is not None or source_id is not None:
                        cursor.execute(
                            """
                            UPDATE mynews_article
                            SET
                                category_id = COALESCE(category_id, %s),
                                source_id = COALESCE(source_id, %s),
                                url = COALESCE(NULLIF(%s, ''), url),
                                image_url = COALESCE(NULLIF(%s, ''), image_url),
                                updated_at = NOW()
                            WHERE id = %s
                            """,
                            (
                                category_id,
                                source_id,
                                link,
                                (message.get("image_url") or "")[:500],
                                db_id,
                            ),
                        )
                    logger.debug("중복 canonical URL, 기존 ID 반환(id=%d): %s", db_id, canonical_url[:60])
                    return db_id
                return None

            db_id = int(result[0])
            keywords = self._normalize_keywords(message.get("keywords", []))
            if keywords:
                self._save_keywords(cursor, db_id, keywords)

            logger.info("PostgreSQL 저장 성공(id=%d): %s", db_id, (message.get("title") or "")[:40])
            return db_id

        except Exception as exc:
            logger.error("PostgreSQL 저장 실패: %s | %s", (message.get("title") or "")[:30], exc)
            raise
        finally:
            cursor.close()

    def _parse_write_date(self, published: Optional[str]) -> datetime:
        """ISO8601/RFC822 등 다양한 날짜 형식을 파싱한다."""
        if not published:
            return datetime.now(timezone.utc)

        value = str(published).strip()
        if not value:
            return datetime.now(timezone.utc)

        try:
            if value.endswith("Z"):
                return datetime.fromisoformat(value.replace("Z", "+00:00"))
            return datetime.fromisoformat(value)
        except (TypeError, ValueError):
            pass

        try:
            return parsedate_to_datetime(value)
        except (TypeError, ValueError):
            logger.warning("발행일 파싱 실패, 현재 시각으로 대체: %s", value)
            return datetime.now(timezone.utc)

    def save_batch(self, messages: List[Dict[str, Any]]) -> List[Optional[int]]:
        """메시지 리스트를 순차 저장하고 ID 목록을 반환한다.

        배치 호출부와의 인터페이스 통일을 위해 제공한다.
        """
        return [self.save(message) for message in messages]

    def _resolve_category_id(self, cursor, category_code: str) -> Optional[int]:
        normalized = normalize_category(category_code)
        canonical_code = (normalized.get("code") or "").strip()
        canonical_label = (normalized.get("label") or canonical_code).strip()

        candidates = category_code_candidates(category_code)
        if not candidates:
            return None

        for candidate in candidates:
            cursor.execute("SELECT id FROM mynews_category WHERE code = %s LIMIT 1", (candidate,))
            row = cursor.fetchone()
            if row:
                return int(row[0])

        if not canonical_code:
            return None

        # 카테고리 마스터가 비어 있는 환경에서도 적재가 끊기지 않도록 자동 생성한다.
        code_value = canonical_code[:20]
        name_value = (canonical_label or code_value)[:50]
        cursor.execute(
            """
            INSERT INTO mynews_category (code, name, display_order, is_active, created_at)
            VALUES (%s, %s, 999, TRUE, NOW())
            ON CONFLICT (code) DO UPDATE
            SET name = EXCLUDED.name
            RETURNING id
            """,
            (code_value, name_value),
        )
        row = cursor.fetchone()
        if row:
            return int(row[0])

        cursor.execute("SELECT id FROM mynews_category WHERE code = %s LIMIT 1", (code_value,))
        row = cursor.fetchone()
        if row:
            return int(row[0])
        return None

    def _resolve_source_id(self, cursor, source_name: str, link: str) -> Optional[int]:
        domain = self._extract_domain(link)
        source_name = self._normalize_source_name(source_name)

        if source_name:
            cursor.execute("SELECT id FROM mynews_source WHERE name = %s LIMIT 1", (source_name,))
            row = cursor.fetchone()
            if row:
                return int(row[0])

        if domain:
            cursor.execute(
                "SELECT id FROM mynews_source WHERE REPLACE(LOWER(domain), 'www.', '') = %s LIMIT 1",
                (domain,),
            )
            row = cursor.fetchone()
            if row:
                return int(row[0])

        if not domain:
            return None

        insert_name = source_name or domain
        try:
            cursor.execute(
                """
                INSERT INTO mynews_source (name, domain, logo_url, is_active, created_at)
                VALUES (%s, %s, '', TRUE, NOW())
                ON CONFLICT (domain) DO UPDATE
                SET name = EXCLUDED.name
                RETURNING id
                """,
                (insert_name, domain),
            )
            row = cursor.fetchone()
            return int(row[0]) if row else None
        except Exception:
            if source_name:
                cursor.execute("SELECT id FROM mynews_source WHERE name = %s LIMIT 1", (source_name,))
                row = cursor.fetchone()
                if row:
                    return int(row[0])
            if domain:
                cursor.execute(
                    "SELECT id FROM mynews_source WHERE REPLACE(LOWER(domain), 'www.', '') = %s LIMIT 1",
                    (domain,),
                )
                row = cursor.fetchone()
                if row:
                    return int(row[0])
            return None

    def _normalize_keywords(self, keywords_raw: Any) -> List[str]:
        """키워드 정규화: 공백 제거, 중복 제거, 개수 제한."""
        if not keywords_raw:
            return []

        if isinstance(keywords_raw, str):
            raw = [k.strip() for k in keywords_raw.split(",")]
        elif isinstance(keywords_raw, list):
            raw = [str(k).strip() for k in keywords_raw]
        else:
            return []

        normalized: List[str] = []
        seen = set()
        for keyword in raw:
            if not keyword:
                continue
            cropped = keyword[:50]
            key = cropped.casefold()
            if key in seen:
                continue
            seen.add(key)
            normalized.append(cropped)
            if len(normalized) >= 20:
                break
        return normalized

    def _save_keywords(self, cursor, article_id: int, keywords: List[str]):
        for keyword in keywords:
            cursor.execute(
                """
                INSERT INTO mynews_keyword (name, count, created_at)
                VALUES (%s, 1, NOW())
                ON CONFLICT (name) DO UPDATE
                SET count = mynews_keyword.count + 1
                RETURNING id
                """,
                (keyword,),
            )
            keyword_row = cursor.fetchone()
            if not keyword_row:
                continue

            keyword_id = int(keyword_row[0])
            cursor.execute(
                """
                INSERT INTO mynews_articlekeyword (article_id, keyword_id, relevance_score, created_at)
                VALUES (%s, %s, 1.0, NOW())
                ON CONFLICT (article_id, keyword_id) DO NOTHING
                """,
                (article_id, keyword_id),
            )

    def _extract_domain(self, link: str) -> str:
        if not link:
            return ""
        parsed = urlparse(link)
        return self._normalize_domain(parsed.netloc)

    def _normalize_source_name(self, source_name: str) -> str:
        return (source_name or "").strip()

    def _normalize_domain(self, domain: str) -> str:
        normalized = (domain or "").lower().strip()
        if normalized.startswith("www."):
            normalized = normalized[4:]
        return normalized

    def close(self):
        if self._conn and not self._conn.closed:
            self._conn.close()
            self._conn = None
