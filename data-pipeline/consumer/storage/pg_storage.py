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
            mapped_code = self._map_to_broad_category(message.get("category", ""))
            category_id = self._resolve_category_id(cursor, mapped_code)
            
            # 메시지 객체 업데이트 (ES 등 후속 저장소에서 사용 가능하도록)
            message["category_id"] = category_id
            message["category"] = mapped_code # 원본 대신 매핑된 한글 이름 전달
            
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
                        image_url,
                        view_count,
                        like_count,
                        created_at,
                        updated_at
                    )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 0, 0, NOW(), NOW())
                ON CONFLICT (url) DO NOTHING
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
                    (message.get("link") or "")[:500],
                    (message.get("image_url") or "")[:500],
                ),
            )
            result = cursor.fetchone()
            if not result:
                # 중복 URL → 기존 article ID 조회 (ES/HDFS upsert용)
                url = (message.get("link") or "")[:500]
                cursor.execute(
                    "SELECT id FROM mynews_article WHERE url = %s",
                    (url,),
                )
                existing = cursor.fetchone()
                if existing:
                    db_id = int(existing[0])
                    logger.debug("중복 URL, 기존 ID 반환(id=%d): %s", db_id, url[:60])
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

    # 데이터셋 분석 기반 18개 대분류 카테고리
    _DATASET_CATEGORIES = {
        "사회", "정치", "산업", "국제", "증권", "경제", "경제·금융", "사회일반", "경제일반",
        "문화·스포츠", "부동산", "교육", "스포츠", "오피니언", "문화일반", "IT·과학", "생활문화", "연예"
    }

    _BROAD_CATEGORY_RULES = [
        # IT·과학
        (["IT", "과학", "테크", "AI", "모바일", "소프트웨어", "핀테크", "통신"], "IT·과학"),
        # 증권
        (["증권", "종목", "공시", "시황", "특징주", "IB", "가상화폐", "암호화폐", "비트코인"], "증권"),
        # 부동산
        (["부동산", "분양", "개발"], "부동산"),
        # 산업
        (["산업", "기업", "제약", "바이오", "자동차", "유통", "ESG", "기업in", "취업", "창업"], "산업"),
        # 생활문화 -> 생활문화 (기존 생활문화, 생활/문화 등 포함)
        (["생활문화", "생활·문화", "생활/문화", "라이프", "여행", "레저",
          "COOKING", "리빙", "뷰티", "패션", "음식", "생활/건강", "생활·건강", "건강", "의료"], "생활문화"),
        # 연예
        (["연예", "연예일반", "TV.방송", "TV·방송", "가요", "영화", "K엔터",
          "대중문화", "해외연예", "방송", "연예·스타", "연예스타", "서경스타"], "연예"),
        # 스포츠
        (["스포츠", "야구", "축구", "골프", "농구", "배구", "올림픽", "아시안게임",
          "K리그", "PGA", "LPGA", "NBA", "메이저리그", "프로야구", "프로축구",
          "프로농구", "서경골프"], "스포츠"),
        # 문화·스포츠
        (["문화·스포츠"], "문화·스포츠"),
        # 정치
        (["정치", "국회", "정당", "대통령", "대선", "선거", "탄핵", "국정감사",
          "대통령실"], "정치"),
        # 경제·금융
        (["경제·금융", "금융"], "경제·금융"),
        # 경제일반
        (["경제일반"], "경제일반"),
        # 경제
        (["경제", "재테크", "자본시장", "보험", "경제콘서트"], "경제"),
        # 국제
        (["국제", "세계", "미국", "중국", "일본", "유럽", "아태", "중동", "러시아",
          "월드24", "글로벌", "트럼프"], "국제"),
        # 오피니언
        (["오피니언", "사설", "칼럼", "기고", "논설"], "오피니언"),
        # 교육
        (["교육"], "교육"),
        # 문화일반
        (["문화일반"], "문화일반"),
        # 문화
        (["문화", "환경", "책", "공연", "미술", "음악", "도서", "BOOK"], "문화"),
        # 사회일반
        (["사회일반"], "사회일반"),
        # 사회 (가장 포괄적이므로 마지막에)
        (["사회", "사건", "사고", "검찰", "법원", "법조", "국방", "외교", "복지",
          "인권", "교통", "재난", "날씨", "지역", "전국", "영남", "호남",
          "충청", "수도권", "강원", "부산", "대구", "광주", "대전", "전북", "제주",
          "인천", "서울", "뉴스"], "사회"),
    ]

    # 캐시: category_code → 데이터셋 카테고리 code
    _category_cache: Dict[str, str] = {}

    @classmethod
    def _map_to_broad_category(cls, raw_category: str) -> str:
        """세부 카테고리를 데이터셋 17개 카테고리로 매핑한다."""
        if not raw_category:
            return "사회"

        # 캐시 확인
        if raw_category in cls._category_cache:
            return cls._category_cache[raw_category]

        # 정확히 데이터셋 카테고리와 일치하면 바로 반환
        if raw_category in cls._DATASET_CATEGORIES:
            cls._category_cache[raw_category] = raw_category
            return raw_category

        # 키워드 매칭
        for keywords, cat_code in cls._BROAD_CATEGORY_RULES:
            for kw in keywords:
                if kw in raw_category:
                    cls._category_cache[raw_category] = cat_code
                    return cat_code

        # 매칭 실패 → 사회 (가장 일반적인 카테고리)
        cls._category_cache[raw_category] = "사회"
        return "사회"

    def _resolve_category_id(self, cursor, category_code: str) -> Optional[int]:
        if not category_code:
            return None

        # 데이터셋 카테고리로 매핑
        mapped_code = self._map_to_broad_category(category_code)

        cursor.execute("SELECT id FROM mynews_category WHERE code = %s LIMIT 1", (mapped_code,))
        row = cursor.fetchone()
        if row:
            return int(row[0])

        # DB에 없으면 '사회'로 폴백
        if mapped_code != "사회":
            logger.warning("카테고리 '%s' (원본: '%s')가 DB에 없음, '사회'로 폴백", mapped_code, category_code)
            cursor.execute("SELECT id FROM mynews_category WHERE code = '사회' LIMIT 1")
            row = cursor.fetchone()
            if row:
                return int(row[0])

        logger.warning("카테고리 해결 실패: %s -> %s", category_code, mapped_code)
        return None


    def _resolve_source_id(self, cursor, source_name: str, link: str) -> Optional[int]:
        domain = self._extract_domain(link)
        source_name = (source_name or "").strip()

        if source_name:
            cursor.execute("SELECT id FROM mynews_source WHERE name = %s LIMIT 1", (source_name,))
            row = cursor.fetchone()
            if row:
                return int(row[0])

        if domain:
            cursor.execute("SELECT id FROM mynews_source WHERE domain = %s LIMIT 1", (domain,))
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
        domain = parsed.netloc.lower().strip()
        if domain.startswith("www."):
            domain = domain[4:]
        return domain

    def close(self):
        if self._conn and not self._conn.closed:
            self._conn.close()
            self._conn = None
