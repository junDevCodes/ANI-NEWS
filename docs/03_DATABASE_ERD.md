# SSAFY Custom News - 데이터베이스 ERD

## 문서 정보

| 항목 | 내용 |
|------|------|
| **문서 버전** | v2.0.0 |
| **최종 수정일** | 2026-02-06 |
| **데이터베이스** | PostgreSQL 16 + pgvector 0.8 |
| **정규화 수준** | 3NF (제3정규형) |

---

## 1. ERD 다이어그램

### 1.1 전체 ERD (정규화 + 감사 추적)

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              USER DOMAIN                                     │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                        auth_user (Django 기본)                       │   │
│  ├─────────────────────────────────────────────────────────────────────┤   │
│  │ id              │ SERIAL       │ PK           │ 사용자 고유 ID       │   │
│  │ username        │ VARCHAR(150) │ UNIQUE       │ 사용자명             │   │
│  │ email           │ VARCHAR(254) │ UNIQUE       │ 이메일               │   │
│  │ password        │ VARCHAR(128) │ NOT NULL     │ 해시된 비밀번호      │   │
│  │ first_name      │ VARCHAR(150) │              │ 이름                 │   │
│  │ last_name       │ VARCHAR(150) │              │ 성                   │   │
│  │ is_staff        │ BOOLEAN      │ DEFAULT F    │ 스태프 여부          │   │
│  │ is_active       │ BOOLEAN      │ DEFAULT T    │ 활성화 여부          │   │
│  │ is_superuser    │ BOOLEAN      │ DEFAULT F    │ 관리자 여부          │   │
│  │ date_joined     │ TIMESTAMP    │ DEFAULT NOW  │ 가입일시             │   │
│  │ last_login      │ TIMESTAMP    │              │ 마지막 로그인        │   │
│  │ failed_login_count │ INTEGER   │ DEFAULT 0    │ 로그인 실패 횟수     │   │
│  │ locked_until    │ TIMESTAMP    │              │ 계정 잠금 해제 시간  │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                          │                │                                 │
│                          │ 1:N            │ 1:N                             │
│                          ▼                ▼                                 │
│  ┌────────────────────────────┐  ┌────────────────────────────┐            │
│  │  mynews_chatsession        │  │  mynews_userarticle        │            │
│  │                            │  │      interaction           │            │
│  │  id (PK)                   │  │                            │            │
│  │  user_id (FK)              │  │  id (PK)                   │            │
│  │  title                     │  │  user_id (FK)              │            │
│  │  is_active                 │  │  article_id (FK)           │            │
│  │  created_at                │  │  interaction_type          │            │
│  │  updated_at                │  │  interaction_date          │            │
│  │  deleted_at (Soft Delete)  │  │  created_at                │            │
│  └─────────────┬──────────────┘  └────────────────────────────┘            │
│                │ 1:N                                                        │
│                ▼                                                            │
│  ┌────────────────────────────┐                                            │
│  │  mynews_chatmessage        │                                            │
│  │                            │                                            │
│  │  id (PK)                   │                                            │
│  │  session_id (FK)           │                                            │
│  │  role (user/assistant)     │                                            │
│  │  content                   │                                            │
│  │  referenced_articles (FK[])│                                            │
│  │  tokens_used               │                                            │
│  │  confidence                │                                            │
│  │  created_at                │                                            │
│  └────────────────────────────┘                                            │
└─────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│                              NEWS DOMAIN (정규화)                            │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                          mynews_category (카테고리)                  │   │
│  ├─────────────────────────────────────────────────────────────────────┤   │
│  │ id              │ SERIAL       │ PK           │ 카테고리 고유 ID     │   │
│  │ code            │ VARCHAR(20)  │ UNIQUE       │ 카테고리 코드        │   │
│  │ name            │ VARCHAR(50)  │ NOT NULL     │ 카테고리명           │   │
│  │ display_order   │ INTEGER      │ DEFAULT 0    │ 표시 순서            │   │
│  │ is_active       │ BOOLEAN      │ DEFAULT T    │ 활성화 여부          │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                              │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                          mynews_source (출처)                        │   │
│  ├─────────────────────────────────────────────────────────────────────┤   │
│  │ id              │ SERIAL       │ PK           │ 출처 고유 ID         │   │
│  │ name            │ VARCHAR(100) │ UNIQUE       │ 출처명 (연합뉴스 등) │   │
│  │ domain          │ VARCHAR(200) │ UNIQUE       │ 도메인 URL           │   │
│  │ logo_url        │ VARCHAR(500) │              │ 출처 로고 이미지     │   │
│  │ is_active       │ BOOLEAN      │ DEFAULT T    │ 활성화 여부          │   │
│  │ created_at      │ TIMESTAMP    │ DEFAULT NOW  │ 생성일시             │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                      │                                      │
│                                      │ 1:N                                  │
│                                      ▼                                      │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                          mynews_article                              │   │
│  ├─────────────────────────────────────────────────────────────────────┤   │
│  │ id              │ SERIAL       │ PK           │ 기사 고유 ID         │   │
│  │ source_id       │ INTEGER      │ FK (source)  │ 출처 외래키          │   │
│  │ category_id     │ INTEGER      │ FK (category)│ 카테고리 외래키      │   │
│  │ title           │ VARCHAR(300) │ NOT NULL     │ 기사 제목            │   │
│  │ summary         │ VARCHAR(500) │              │ 기사 요약 (2-3줄)    │   │
│  │ writer          │ VARCHAR(255) │              │ 작성자               │   │
│  │ write_date      │ TIMESTAMP    │ NOT NULL     │ 작성일시             │   │
│  │ content         │ TEXT         │ NOT NULL     │ 기사 본문            │   │
│  │ url             │ VARCHAR(500) │ UNIQUE       │ 원본 기사 URL        │   │
│  │ image_url       │ VARCHAR(500) │              │ 대표 이미지 URL      │   │
│  │ view_count      │ INTEGER      │ DEFAULT 0    │ 조회수               │   │
│  │ like_count      │ INTEGER      │ DEFAULT 0    │ 좋아요 수 (캐시)     │   │
│  │ embedding       │ VECTOR(1536) │ NOT NULL     │ 텍스트 임베딩 벡터   │   │
│  │ created_at      │ TIMESTAMP    │ DEFAULT NOW  │ DB 생성일시          │   │
│  │ updated_at      │ TIMESTAMP    │              │ 수정일시             │   │
│  │ deleted_at      │ TIMESTAMP    │              │ 삭제일시 (Soft Del)  │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                          │                │                                 │
│                          │ 1:N            │ N:M                             │
│                          ▼                ▼                                 │
│  ┌────────────────────────────┐  ┌────────────────────────────┐            │
│  │  mynews_userarticle        │  │  mynews_articlekeyword     │            │
│  │      interaction           │  │      (중간 테이블)         │            │
│  └────────────────────────────┘  │                            │            │
│                                  │  id (PK)                   │            │
│                                  │  article_id (FK)           │            │
│                                  │  keyword_id (FK)           │            │
│                                  │  relevance_score           │            │
│                                  └─────────────┬──────────────┘            │
│                                                │ N:1                        │
│                                                ▼                            │
│                                  ┌────────────────────────────┐            │
│                                  │  mynews_keyword            │            │
│                                  │                            │            │
│                                  │  id (PK)                   │            │
│                                  │  name (UNIQUE)             │            │
│                                  │  count (사용 횟수)         │            │
│                                  │  created_at                │            │
│                                  └────────────────────────────┘            │
└─────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│                              MARKET DOMAIN (시장/주식)                       │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                          mynews_stock (종목)                         │   │
│  ├─────────────────────────────────────────────────────────────────────┤   │
│  │ id              │ SERIAL       │ PK           │ 종목 고유 ID         │   │
│  │ symbol          │ VARCHAR(20)  │ UNIQUE       │ 종목 코드 (AAPL 등)  │   │
│  │ name            │ VARCHAR(100) │ NOT NULL     │ 종목명               │   │
│  │ market          │ VARCHAR(50)  │ ENUM         │ 시장 (KOSPI 등)      │   │
│  │ logo_url        │ VARCHAR(500) │              │ 기업 로고            │   │
│  │ is_active       │ BOOLEAN      │ DEFAULT T    │ 활성화 여부          │   │
│  │ created_at      │ TIMESTAMP    │ DEFAULT NOW  │ 생성일시             │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                      │                                      │
│                                      │ 1:N                                  │
│                                      ▼                                      │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                      mynews_stockprice (시세) - 파티셔닝            │   │
│  ├─────────────────────────────────────────────────────────────────────┤   │
│  │ id              │ SERIAL       │ PK (복합)    │ 시세 고유 ID         │   │
│  │ stock_id        │ INTEGER      │ FK (stock)   │ 종목 외래키          │   │
│  │ price           │ DECIMAL(15,2)│ NOT NULL     │ 현재가               │   │
│  │ change_percent  │ DECIMAL(8,4) │ NOT NULL     │ 등락률 (%)           │   │
│  │ volume          │ BIGINT       │              │ 거래량               │   │
│  │ recorded_at     │ TIMESTAMP    │ NOT NULL     │ 기록 시점 (파티션키) │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                              │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                    mynews_articlestock (기사-종목 연결)              │   │
│  ├─────────────────────────────────────────────────────────────────────┤   │
│  │ id              │ SERIAL       │ PK           │ 연결 고유 ID         │   │
│  │ article_id      │ INTEGER      │ FK (article) │ 기사 외래키          │   │
│  │ stock_id        │ INTEGER      │ FK (stock)   │ 종목 외래키          │   │
│  │ relevance_score │ DECIMAL(5,4) │              │ 관련도 점수 (0~1)    │   │
│  │ sentiment       │ VARCHAR(20)  │ ENUM         │ 감성 (pos/neg/neu)   │   │
│  │ sentiment_score │ DECIMAL(5,4) │              │ 감성 점수 (0~1)      │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│                              AUDIT DOMAIN (감사 추적)                        │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                          mynews_auditlog (감사 로그)                 │   │
│  ├─────────────────────────────────────────────────────────────────────┤   │
│  │ id              │ BIGSERIAL    │ PK           │ 로그 고유 ID         │   │
│  │ table_name      │ VARCHAR(50)  │ NOT NULL     │ 테이블명             │   │
│  │ record_id       │ INTEGER      │ NOT NULL     │ 레코드 ID            │   │
│  │ action          │ VARCHAR(10)  │ NOT NULL     │ INSERT/UPDATE/DELETE │   │
│  │ old_data        │ JSONB        │              │ 변경 전 데이터       │   │
│  │ new_data        │ JSONB        │              │ 변경 후 데이터       │   │
│  │ user_id         │ INTEGER      │ FK (user)    │ 수행 사용자          │   │
│  │ ip_address      │ INET         │              │ 클라이언트 IP        │   │
│  │ user_agent      │ TEXT         │              │ 브라우저 정보        │   │
│  │ created_at      │ TIMESTAMP    │ DEFAULT NOW  │ 발생일시             │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                              │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                      mynews_passwordhistory (비밀번호 이력)          │   │
│  ├─────────────────────────────────────────────────────────────────────┤   │
│  │ id              │ SERIAL       │ PK           │ 이력 고유 ID         │   │
│  │ user_id         │ INTEGER      │ FK (user)    │ 사용자 외래키        │   │
│  │ password_hash   │ VARCHAR(128) │ NOT NULL     │ 이전 비밀번호 해시   │   │
│  │ created_at      │ TIMESTAMP    │ DEFAULT NOW  │ 변경일시             │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 1.2 ER 관계도 (간략)

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                                                                              │
│    ┌──────────────┐                    ┌──────────────┐                     │
│    │  auth_user   │────────────────────│ chat_session │                     │
│    │              │  1              N  │              │                     │
│    │  id (PK)     │                    │  id (PK)     │                     │
│    │  email       │                    │  user_id(FK) │                     │
│    │  username    │                    │  title       │                     │
│    │  locked_until│                    │  deleted_at  │                     │
│    └──────┬───────┘                    └──────┬───────┘                     │
│           │                                   │                              │
│           │ 1                                 │ 1                            │
│           │                                   │                              │
│           ▼ N                                 ▼ N                            │
│    ┌──────────────────────┐           ┌──────────────────┐                  │
│    │ user_article_        │           │  chat_message    │                  │
│    │    interaction       │           │                  │                  │
│    │                      │           │  id (PK)         │                  │
│    │  id (PK)             │           │  session_id(FK)  │                  │
│    │  user_id (FK) ───────┤           │  role            │                  │
│    │  article_id (FK) ────┤───┐       │  content         │                  │
│    │  interaction_type    │   │       │  tokens_used     │                  │
│    │  interaction_date    │   │       │  confidence      │                  │
│    └──────────────────────┘   │       └──────────────────┘                  │
│                               │                                              │
│                               │ N                                            │
│                               │                                              │
│  ┌────────────┐               ▼ 1                                            │
│  │  category  │        ┌─────────────────────────────────┐                  │
│  │            │────────│         mynews_article          │                  │
│  │  id (PK)   │ 1    N │                                 │                  │
│  │  code      │        │  id (PK)                        │                  │
│  │  name      │        │  source_id (FK)                 │                  │
│  └────────────┘        │  category_id (FK)               │                  │
│                        │  title                          │                  │
│    ┌────────────┐      │  summary                        │──────┐           │
│    │  source    │──────│  image_url                      │      │           │
│    │            │ 1  N │  content                        │      │           │
│    │  id (PK)   │      │  embedding (VECTOR)             │      │           │
│    │  name      │      │  view_count, like_count         │      │           │
│    │  domain    │      │  deleted_at (Soft Delete)       │      │           │
│    │  logo_url  │      └─────────────┬───────────────────┘      │           │
│    └────────────┘                    │                          │           │
│                                      │ N                        │ N         │
│                                      │                          │           │
│                                      ▼ M                        ▼ M         │
│                        ┌─────────────────────────┐   ┌─────────────────┐   │
│                        │   article_keyword       │   │  article_stock  │   │
│                        │      (중간 테이블)       │   │   (중간 테이블)  │   │
│                        │                         │   │                 │   │
│                        │  article_id (FK)        │   │  article_id(FK) │   │
│                        │  keyword_id (FK)        │   │  stock_id (FK)  │   │
│                        │  relevance_score        │   │  sentiment      │   │
│                        └────────────┬────────────┘   └────────┬────────┘   │
│                                     │                         │             │
│                                     │ N                       │ N           │
│                                     │                         │             │
│                                     ▼ 1                       ▼ 1           │
│                        ┌─────────────────────┐    ┌─────────────────────┐  │
│                        │     keyword         │    │       stock         │  │
│                        │                     │    │                     │  │
│                        │  id (PK)            │    │  id (PK)            │  │
│                        │  name (UNIQUE)      │    │  symbol (UNIQUE)    │  │
│                        │  count              │    │  name               │  │
│                        └─────────────────────┘    │  market             │  │
│                                                   └──────────┬──────────┘  │
│                                                              │              │
│                                                              │ 1            │
│                                                              │              │
│                                                              ▼ N            │
│                                                   ┌─────────────────────┐  │
│                                                   │  stock_price        │  │
│                                                   │  (파티셔닝)          │  │
│                                                   │  id (PK)            │  │
│                                                   │  stock_id (FK)      │  │
│                                                   │  price              │  │
│                                                   │  change_percent     │  │
│                                                   │  recorded_at        │  │
│                                                   └─────────────────────┘  │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. 테이블 상세 스키마

### 2.1 mynews_category (카테고리 - 정규화)

```sql
-- 카테고리 테이블 (정규화: 동적 카테고리 관리)
CREATE TABLE mynews_category (
    id SERIAL PRIMARY KEY,
    code VARCHAR(20) NOT NULL UNIQUE,
    name VARCHAR(50) NOT NULL,
    display_order INTEGER DEFAULT 0,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT NOW()
);

-- 초기 데이터
INSERT INTO mynews_category (code, name, display_order) VALUES
    ('ALL', '전체', 0),
    ('IT_SCIENCE', 'IT_과학', 1),
    ('HEALTH', '건강', 2),
    ('ECONOMY', '경제', 3),
    ('EDUCATION', '교육', 4),
    ('INTERNATIONAL', '국제', 5),
    ('LIFESTYLE', '라이프스타일', 6),
    ('CULTURE', '문화', 7),
    ('INCIDENT', '사건사고', 8),
    ('SOCIETY', '사회일반', 9),
    ('INDUSTRY', '산업', 10),
    ('SPORTS', '스포츠', 11),
    ('WELFARE', '여성복지', 12),
    ('TRAVEL', '여행레저', 13),
    ('ENTERTAINMENT', '연예', 14),
    ('POLITICS', '정치', 15),
    ('REGION', '지역', 16),
    ('HOBBY', '취미', 17);

CREATE INDEX idx_category_code ON mynews_category(code);
CREATE INDEX idx_category_order ON mynews_category(display_order) WHERE is_active = TRUE;

COMMENT ON TABLE mynews_category IS '뉴스 카테고리 마스터 테이블';
```

---

### 2.2 mynews_source (출처 - 정규화)

```sql
-- 출처(언론사) 테이블
CREATE TABLE mynews_source (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE,
    domain VARCHAR(200) NOT NULL UNIQUE,
    logo_url VARCHAR(500),
    rss_url VARCHAR(500),
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP
);

CREATE INDEX idx_source_name ON mynews_source(name);
CREATE INDEX idx_source_active ON mynews_source(is_active) WHERE is_active = TRUE;

COMMENT ON TABLE mynews_source IS '뉴스 출처(언론사) 테이블';
```

---

### 2.3 mynews_keyword (키워드 - 정규화)

```sql
-- 키워드 테이블 (정규화된 키워드 관리)
CREATE TABLE mynews_keyword (
    id SERIAL PRIMARY KEY,
    name VARCHAR(50) NOT NULL UNIQUE,
    count INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP
);

CREATE INDEX idx_keyword_name ON mynews_keyword(name);
CREATE INDEX idx_keyword_count ON mynews_keyword(count DESC);

-- 인기 키워드 조회용 부분 인덱스
CREATE INDEX idx_keyword_popular ON mynews_keyword(count DESC)
WHERE count >= 10;

COMMENT ON TABLE mynews_keyword IS '키워드 마스터 테이블';
```

---

### 2.4 mynews_article (기사)

```sql
-- 확장 기능 활성화
CREATE EXTENSION IF NOT EXISTS vector;

-- 기사 테이블
CREATE TABLE mynews_article (
    id SERIAL PRIMARY KEY,
    source_id INTEGER REFERENCES mynews_source(id) ON DELETE SET NULL,
    category_id INTEGER REFERENCES mynews_category(id) ON DELETE SET NULL,
    title VARCHAR(300) NOT NULL,
    summary VARCHAR(500),
    writer VARCHAR(255),
    write_date TIMESTAMP NOT NULL,
    content TEXT NOT NULL,
    url VARCHAR(500) NOT NULL UNIQUE,
    image_url VARCHAR(500),
    view_count INTEGER DEFAULT 0,
    like_count INTEGER DEFAULT 0,
    embedding VECTOR(1536) NOT NULL,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP,
    deleted_at TIMESTAMP,  -- Soft Delete

    CONSTRAINT check_view_count CHECK (view_count >= 0),
    CONSTRAINT check_like_count CHECK (like_count >= 0)
);

-- 기본 인덱스
CREATE INDEX idx_article_source ON mynews_article(source_id);
CREATE INDEX idx_article_category ON mynews_article(category_id);
CREATE INDEX idx_article_write_date ON mynews_article(write_date DESC);
CREATE INDEX idx_article_view_count ON mynews_article(view_count DESC);
CREATE INDEX idx_article_like_count ON mynews_article(like_count DESC);

-- Soft Delete 인덱스 (삭제되지 않은 기사만 조회)
CREATE INDEX idx_article_active ON mynews_article(id)
WHERE deleted_at IS NULL;

-- 복합 인덱스 (카테고리별 최신순)
CREATE INDEX idx_article_category_date ON mynews_article(category_id, write_date DESC)
WHERE deleted_at IS NULL;

-- 벡터 인덱스 (HNSW - 빠른 근사 검색)
CREATE INDEX idx_article_embedding ON mynews_article
USING hnsw (embedding vector_cosine_ops)
WITH (m = 16, ef_construction = 64);

-- 전문 검색용 GIN 인덱스
CREATE INDEX idx_article_title_gin ON mynews_article
USING gin(to_tsvector('simple', title));

COMMENT ON TABLE mynews_article IS '뉴스 기사 테이블';
COMMENT ON COLUMN mynews_article.summary IS '기사 요약 (탐색 페이지 미리보기용)';
COMMENT ON COLUMN mynews_article.image_url IS '기사 대표 이미지 URL';
COMMENT ON COLUMN mynews_article.view_count IS '조회수 (인기순 정렬용)';
COMMENT ON COLUMN mynews_article.like_count IS '좋아요 수 캐시 (성능 최적화)';
COMMENT ON COLUMN mynews_article.deleted_at IS 'Soft Delete 일시';
```

---

### 2.5 mynews_articlekeyword (기사-키워드 중간 테이블)

```sql
-- 기사-키워드 N:M 관계 테이블
CREATE TABLE mynews_articlekeyword (
    id SERIAL PRIMARY KEY,
    article_id INTEGER NOT NULL REFERENCES mynews_article(id) ON DELETE CASCADE,
    keyword_id INTEGER NOT NULL REFERENCES mynews_keyword(id) ON DELETE CASCADE,
    relevance_score DECIMAL(5,4) DEFAULT 1.0,
    created_at TIMESTAMP DEFAULT NOW(),

    CONSTRAINT unique_article_keyword UNIQUE (article_id, keyword_id),
    CONSTRAINT check_relevance CHECK (relevance_score >= 0 AND relevance_score <= 1)
);

CREATE INDEX idx_articlekeyword_article ON mynews_articlekeyword(article_id);
CREATE INDEX idx_articlekeyword_keyword ON mynews_articlekeyword(keyword_id);

COMMENT ON TABLE mynews_articlekeyword IS '기사-키워드 N:M 관계 테이블';
```

---

### 2.6 mynews_userarticleinteraction (사용자-기사 상호작용)

```sql
CREATE TABLE mynews_userarticleinteraction (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL,
    article_id INTEGER NOT NULL,
    interaction_type VARCHAR(10) NOT NULL,
    interaction_date TIMESTAMP NOT NULL DEFAULT NOW(),
    created_at TIMESTAMP DEFAULT NOW(),

    CONSTRAINT fk_user
        FOREIGN KEY (user_id)
        REFERENCES auth_user(id)
        ON DELETE CASCADE,

    CONSTRAINT fk_article
        FOREIGN KEY (article_id)
        REFERENCES mynews_article(id)
        ON DELETE CASCADE,

    CONSTRAINT check_interaction_type
        CHECK (interaction_type IN ('like', 'read')),

    -- 동일 사용자가 같은 기사에 같은 타입 상호작용은 1회만
    CONSTRAINT unique_user_article_type UNIQUE (user_id, article_id, interaction_type)
);

-- 기본 인덱스
CREATE INDEX idx_interaction_user ON mynews_userarticleinteraction(user_id);
CREATE INDEX idx_interaction_article ON mynews_userarticleinteraction(article_id);
CREATE INDEX idx_interaction_type ON mynews_userarticleinteraction(interaction_type);
CREATE INDEX idx_interaction_date ON mynews_userarticleinteraction(interaction_date DESC);

-- 복합 인덱스 (사용자의 특정 타입 상호작용 조회용)
CREATE INDEX idx_interaction_user_type
ON mynews_userarticleinteraction(user_id, interaction_type);

-- 복합 인덱스 (사용자의 좋아요 목록)
CREATE INDEX idx_interaction_user_like
ON mynews_userarticleinteraction(user_id, interaction_date DESC)
WHERE interaction_type = 'like';

-- 복합 인덱스 (대시보드: 최근 7일 읽기 통계)
CREATE INDEX idx_interaction_read_stats
ON mynews_userarticleinteraction(user_id, interaction_date)
WHERE interaction_type = 'read';

COMMENT ON TABLE mynews_userarticleinteraction IS '사용자-기사 상호작용 테이블';
COMMENT ON COLUMN mynews_userarticleinteraction.interaction_type IS '상호작용 유형: like(좋아요), read(읽음)';
```

---

### 2.7 mynews_chatsession (AI 대화 세션)

```sql
-- AI 채팅 세션 테이블
CREATE TABLE mynews_chatsession (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES auth_user(id) ON DELETE CASCADE,
    title VARCHAR(200) DEFAULT '새 대화',
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    deleted_at TIMESTAMP  -- Soft Delete
);

CREATE INDEX idx_chatsession_user ON mynews_chatsession(user_id);
CREATE INDEX idx_chatsession_updated ON mynews_chatsession(updated_at DESC);

-- 활성 세션만 조회
CREATE INDEX idx_chatsession_active ON mynews_chatsession(user_id, updated_at DESC)
WHERE deleted_at IS NULL AND is_active = TRUE;

COMMENT ON TABLE mynews_chatsession IS 'AI 채팅 세션 (대화 히스토리 그룹)';
```

---

### 2.8 mynews_chatmessage (AI 대화 메시지)

```sql
-- AI 채팅 메시지 테이블
CREATE TABLE mynews_chatmessage (
    id SERIAL PRIMARY KEY,
    session_id INTEGER NOT NULL REFERENCES mynews_chatsession(id) ON DELETE CASCADE,
    role VARCHAR(20) NOT NULL,
    content TEXT NOT NULL,
    referenced_articles INTEGER[] DEFAULT '{}',
    tokens_used INTEGER DEFAULT 0,
    confidence DECIMAL(5,4),
    created_at TIMESTAMP DEFAULT NOW(),

    CONSTRAINT check_role CHECK (role IN ('user', 'assistant', 'system')),
    CONSTRAINT check_tokens CHECK (tokens_used >= 0),
    CONSTRAINT check_confidence CHECK (confidence IS NULL OR (confidence >= 0 AND confidence <= 1))
);

CREATE INDEX idx_chatmessage_session ON mynews_chatmessage(session_id);
CREATE INDEX idx_chatmessage_created ON mynews_chatmessage(created_at);

-- 세션별 메시지 조회
CREATE INDEX idx_chatmessage_session_order ON mynews_chatmessage(session_id, created_at);

COMMENT ON TABLE mynews_chatmessage IS 'AI 채팅 개별 메시지';
COMMENT ON COLUMN mynews_chatmessage.role IS '메시지 역할: user(사용자), assistant(AI), system(시스템)';
COMMENT ON COLUMN mynews_chatmessage.referenced_articles IS '참조된 기사 ID 배열 (AI 응답 시)';
COMMENT ON COLUMN mynews_chatmessage.tokens_used IS 'LLM 토큰 사용량';
```

---

### 2.9 mynews_stock (주식 종목)

```sql
-- 주식 종목 마스터 테이블
CREATE TABLE mynews_stock (
    id SERIAL PRIMARY KEY,
    symbol VARCHAR(20) NOT NULL UNIQUE,
    name VARCHAR(100) NOT NULL,
    market VARCHAR(50) NOT NULL,
    logo_url VARCHAR(500),
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP,

    CONSTRAINT check_market CHECK (market IN (
        'KOSPI', 'KOSDAQ', 'NASDAQ', 'NYSE', 'CRYPTO', 'INDEX'
    ))
);

CREATE INDEX idx_stock_symbol ON mynews_stock(symbol);
CREATE INDEX idx_stock_market ON mynews_stock(market);
CREATE INDEX idx_stock_active ON mynews_stock(is_active) WHERE is_active = TRUE;

COMMENT ON TABLE mynews_stock IS '주식/지수/암호화폐 종목 마스터';
```

---

### 2.10 mynews_stockprice (종목 시세 - 파티셔닝)

```sql
-- 종목 시세 테이블 (월별 파티셔닝)
CREATE TABLE mynews_stockprice (
    id SERIAL,
    stock_id INTEGER NOT NULL REFERENCES mynews_stock(id) ON DELETE CASCADE,
    price DECIMAL(15,2) NOT NULL,
    change_percent DECIMAL(8,4) NOT NULL,
    volume BIGINT,
    recorded_at TIMESTAMP NOT NULL,

    PRIMARY KEY (id, recorded_at),  -- 파티션 키 포함

    CONSTRAINT check_price CHECK (price >= 0)
) PARTITION BY RANGE (recorded_at);

-- 월별 파티션 생성 (예시: 2026년)
CREATE TABLE mynews_stockprice_2026_01 PARTITION OF mynews_stockprice
    FOR VALUES FROM ('2026-01-01') TO ('2026-02-01');
CREATE TABLE mynews_stockprice_2026_02 PARTITION OF mynews_stockprice
    FOR VALUES FROM ('2026-02-01') TO ('2026-03-01');
CREATE TABLE mynews_stockprice_2026_03 PARTITION OF mynews_stockprice
    FOR VALUES FROM ('2026-03-01') TO ('2026-04-01');
-- ... 추가 파티션 생성

-- 인덱스 (파티션별 자동 생성)
CREATE INDEX idx_stockprice_stock ON mynews_stockprice(stock_id);
CREATE INDEX idx_stockprice_recorded ON mynews_stockprice(recorded_at DESC);

-- 복합 인덱스 (종목별 최신 시세)
CREATE INDEX idx_stockprice_stock_latest ON mynews_stockprice(stock_id, recorded_at DESC);

COMMENT ON TABLE mynews_stockprice IS '종목 시세 시계열 데이터 (월별 파티셔닝)';
```

---

### 2.11 mynews_articlestock (기사-종목 연결)

```sql
-- 기사-종목 관계 테이블 (뉴스에 언급된 종목)
CREATE TABLE mynews_articlestock (
    id SERIAL PRIMARY KEY,
    article_id INTEGER NOT NULL REFERENCES mynews_article(id) ON DELETE CASCADE,
    stock_id INTEGER NOT NULL REFERENCES mynews_stock(id) ON DELETE CASCADE,
    relevance_score DECIMAL(5,4) DEFAULT 1.0,
    sentiment VARCHAR(20),
    sentiment_score DECIMAL(5,4),
    created_at TIMESTAMP DEFAULT NOW(),

    CONSTRAINT unique_article_stock UNIQUE (article_id, stock_id),
    CONSTRAINT check_sentiment CHECK (sentiment IN ('positive', 'negative', 'neutral')),
    CONSTRAINT check_relevance CHECK (relevance_score >= 0 AND relevance_score <= 1),
    CONSTRAINT check_sentiment_score CHECK (sentiment_score IS NULL OR (sentiment_score >= 0 AND sentiment_score <= 1))
);

CREATE INDEX idx_articlestock_article ON mynews_articlestock(article_id);
CREATE INDEX idx_articlestock_stock ON mynews_articlestock(stock_id);

-- 종목별 관련 기사 조회
CREATE INDEX idx_articlestock_stock_date ON mynews_articlestock(stock_id, created_at DESC);

COMMENT ON TABLE mynews_articlestock IS '기사-종목 N:M 관계 테이블';
COMMENT ON COLUMN mynews_articlestock.relevance_score IS '기사-종목 관련도 (0~1)';
COMMENT ON COLUMN mynews_articlestock.sentiment IS '해당 종목에 대한 기사 감성 (긍정/부정/중립)';
```

---

### 2.12 mynews_auditlog (감사 로그)

```sql
-- 감사 로그 테이블
CREATE TABLE mynews_auditlog (
    id BIGSERIAL PRIMARY KEY,
    table_name VARCHAR(50) NOT NULL,
    record_id INTEGER NOT NULL,
    action VARCHAR(10) NOT NULL,
    old_data JSONB,
    new_data JSONB,
    changed_fields TEXT[],  -- 변경된 필드 목록
    user_id INTEGER REFERENCES auth_user(id) ON DELETE SET NULL,
    ip_address INET,
    user_agent TEXT,
    created_at TIMESTAMP DEFAULT NOW(),

    CONSTRAINT check_action CHECK (action IN ('INSERT', 'UPDATE', 'DELETE'))
);

-- 인덱스
CREATE INDEX idx_auditlog_table ON mynews_auditlog(table_name);
CREATE INDEX idx_auditlog_record ON mynews_auditlog(table_name, record_id);
CREATE INDEX idx_auditlog_user ON mynews_auditlog(user_id);
CREATE INDEX idx_auditlog_created ON mynews_auditlog(created_at DESC);

-- 파티셔닝 고려 (로그 양이 많을 경우)
-- 월별 파티셔닝으로 변경 가능

COMMENT ON TABLE mynews_auditlog IS '데이터 변경 감사 로그';
```

---

### 2.13 mynews_passwordhistory (비밀번호 이력)

```sql
-- 비밀번호 이력 테이블 (재사용 방지)
CREATE TABLE mynews_passwordhistory (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES auth_user(id) ON DELETE CASCADE,
    password_hash VARCHAR(128) NOT NULL,
    created_at TIMESTAMP DEFAULT NOW()
);

-- 최근 3개 비밀번호만 유지 (트리거로 관리)
CREATE INDEX idx_passwordhistory_user ON mynews_passwordhistory(user_id, created_at DESC);

COMMENT ON TABLE mynews_passwordhistory IS '비밀번호 이력 (최근 3개 저장)';
```

---

## 3. 트리거 및 함수

### 3.1 감사 로그 트리거

```sql
-- 감사 로그 생성 함수
CREATE OR REPLACE FUNCTION audit_trigger_func()
RETURNS TRIGGER AS $$
DECLARE
    changed_fields TEXT[] := '{}';
    field TEXT;
BEGIN
    IF TG_OP = 'INSERT' THEN
        INSERT INTO mynews_auditlog (table_name, record_id, action, new_data, created_at)
        VALUES (TG_TABLE_NAME, NEW.id, 'INSERT', to_jsonb(NEW), NOW());
        RETURN NEW;
    ELSIF TG_OP = 'UPDATE' THEN
        -- 변경된 필드 추출
        FOR field IN SELECT key FROM jsonb_each(to_jsonb(NEW))
        LOOP
            IF to_jsonb(NEW) -> field IS DISTINCT FROM to_jsonb(OLD) -> field THEN
                changed_fields := array_append(changed_fields, field);
            END IF;
        END LOOP;

        INSERT INTO mynews_auditlog (table_name, record_id, action, old_data, new_data, changed_fields, created_at)
        VALUES (TG_TABLE_NAME, NEW.id, 'UPDATE', to_jsonb(OLD), to_jsonb(NEW), changed_fields, NOW());
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        INSERT INTO mynews_auditlog (table_name, record_id, action, old_data, created_at)
        VALUES (TG_TABLE_NAME, OLD.id, 'DELETE', to_jsonb(OLD), NOW());
        RETURN OLD;
    END IF;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

-- 주요 테이블에 트리거 적용
CREATE TRIGGER audit_article_trigger
    AFTER INSERT OR UPDATE OR DELETE ON mynews_article
    FOR EACH ROW EXECUTE FUNCTION audit_trigger_func();

CREATE TRIGGER audit_user_trigger
    AFTER INSERT OR UPDATE OR DELETE ON auth_user
    FOR EACH ROW EXECUTE FUNCTION audit_trigger_func();
```

### 3.2 좋아요 수 동기화 트리거

```sql
-- 좋아요 수 업데이트 함수 (비동기 처리 권장)
CREATE OR REPLACE FUNCTION update_like_count()
RETURNS TRIGGER AS $$
BEGIN
    IF TG_OP = 'INSERT' AND NEW.interaction_type = 'like' THEN
        UPDATE mynews_article
        SET like_count = like_count + 1,
            updated_at = NOW()
        WHERE id = NEW.article_id;
    ELSIF TG_OP = 'DELETE' AND OLD.interaction_type = 'like' THEN
        UPDATE mynews_article
        SET like_count = GREATEST(like_count - 1, 0),
            updated_at = NOW()
        WHERE id = OLD.article_id;
    END IF;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER update_article_like_count
    AFTER INSERT OR DELETE ON mynews_userarticleinteraction
    FOR EACH ROW EXECUTE FUNCTION update_like_count();
```

### 3.3 비밀번호 이력 관리 트리거

```sql
-- 비밀번호 변경 시 이력 저장 (최근 3개 유지)
CREATE OR REPLACE FUNCTION manage_password_history()
RETURNS TRIGGER AS $$
BEGIN
    IF TG_OP = 'UPDATE' AND OLD.password IS DISTINCT FROM NEW.password THEN
        -- 이전 비밀번호 저장
        INSERT INTO mynews_passwordhistory (user_id, password_hash)
        VALUES (NEW.id, OLD.password);

        -- 3개 초과 시 오래된 것 삭제
        DELETE FROM mynews_passwordhistory
        WHERE id IN (
            SELECT id FROM mynews_passwordhistory
            WHERE user_id = NEW.id
            ORDER BY created_at DESC
            OFFSET 3
        );
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER password_history_trigger
    AFTER UPDATE ON auth_user
    FOR EACH ROW EXECUTE FUNCTION manage_password_history();
```

---

## 4. 벡터 검색 쿼리

### 4.1 코사인 유사도 기반 추천

```python
from pgvector.django import CosineDistance
from django.db.models import Avg

# 사용자가 좋아요한 기사들의 평균 임베딩 계산
liked_articles = Article.objects.filter(
    interactions__user_id=user_id,
    interactions__interaction_type='like',
    deleted_at__isnull=True
)

if liked_articles.count() >= 3:
    # 평균 임베딩 계산
    avg_embedding = liked_articles.aggregate(
        Avg('embedding')
    )['embedding__avg']

    # 코사인 유사도 기반 추천 (이미 상호작용한 기사 제외)
    interacted_ids = UserArticleInteraction.objects.filter(
        user_id=user_id
    ).values_list('article_id', flat=True)

    recommended = Article.objects.filter(
        deleted_at__isnull=True
    ).exclude(
        id__in=interacted_ids
    ).annotate(
        similarity=1 - CosineDistance('embedding', avg_embedding)
    ).order_by('-similarity')[:10]
```

### 4.2 SQL 직접 쿼리

```sql
-- 코사인 유사도로 유사한 기사 조회
WITH user_avg_embedding AS (
    SELECT AVG(a.embedding) as avg_emb
    FROM mynews_article a
    JOIN mynews_userarticleinteraction i ON a.id = i.article_id
    WHERE i.user_id = :user_id
      AND i.interaction_type = 'like'
      AND a.deleted_at IS NULL
)
SELECT
    a.id,
    a.title,
    1 - (a.embedding <=> (SELECT avg_emb FROM user_avg_embedding)) AS similarity
FROM mynews_article a
WHERE a.deleted_at IS NULL
  AND a.id NOT IN (
      SELECT article_id FROM mynews_userarticleinteraction
      WHERE user_id = :user_id
  )
ORDER BY a.embedding <=> (SELECT avg_emb FROM user_avg_embedding)
LIMIT 10;
```

---

## 5. Elasticsearch 인덱스 매핑

```json
{
  "settings": {
    "number_of_shards": 3,
    "number_of_replicas": 1,
    "analysis": {
      "analyzer": {
        "nori_analyzer": {
          "type": "custom",
          "tokenizer": "nori_tokenizer",
          "filter": ["nori_part_of_speech", "lowercase"]
        }
      },
      "tokenizer": {
        "nori_tokenizer": {
          "type": "nori_tokenizer",
          "decompound_mode": "mixed"
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "id": { "type": "integer" },
      "title": {
        "type": "text",
        "analyzer": "nori_analyzer",
        "fields": {
          "keyword": { "type": "keyword" },
          "suggest": {
            "type": "completion",
            "analyzer": "nori_analyzer"
          }
        }
      },
      "summary": {
        "type": "text",
        "analyzer": "nori_analyzer"
      },
      "content": {
        "type": "text",
        "analyzer": "nori_analyzer"
      },
      "writer": {
        "type": "text",
        "fields": {
          "keyword": { "type": "keyword" }
        }
      },
      "write_date": {
        "type": "date",
        "format": "strict_date_optional_time||epoch_millis"
      },
      "category_id": { "type": "integer" },
      "category_name": { "type": "keyword" },
      "source_id": { "type": "integer" },
      "source_name": { "type": "keyword" },
      "keywords": { "type": "keyword" },
      "url": { "type": "keyword" },
      "image_url": { "type": "keyword" },
      "view_count": { "type": "integer" },
      "like_count": { "type": "integer" },
      "created_at": { "type": "date" }
    }
  }
}
```

---

## 6. 데이터 흐름

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         실시간 데이터 파이프라인                              │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  [RSS 피드]                                                                  │
│      │                                                                       │
│      ▼                                                                       │
│  [Kafka Producer] ──────► [Kafka Topic: news.raw]                           │
│                                   │                                          │
│                                   ├───────────────────┐                      │
│                                   ▼                   ▼                      │
│                          [Flink Consumer]    [DLQ: news.dlq]                │
│                                   │                                          │
│                    ┌──────────────┼──────────────┐                          │
│                    ▼              ▼              ▼                          │
│             [PostgreSQL]  [Elasticsearch]    [HDFS]                         │
│             (mynews_*)     (news index)   (/user/news/)                     │
│                    │                                                         │
│                    │                                                         │
│                    ▼                                                         │
│             [Debezium CDC] ──► [Kafka: news.cdc] ──► [ES Connector]         │
│             (변경 캡처)         (CDC 이벤트)         (ES 동기화)             │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│                         추천 알고리즘 데이터 흐름                             │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  [사용자 좋아요]                                                              │
│      │                                                                       │
│      ▼                                                                       │
│  [userarticleinteraction]                                                    │
│      │                                                                       │
│      ▼                                                                       │
│  [사용자 프로필 계산]                                                         │
│      │                                                                       │
│      ├── 좋아요 기사의 평균 임베딩 계산                                       │
│      ├── 선호 카테고리 집계                                                   │
│      └── 선호 키워드 집계                                                     │
│      │                                                                       │
│      ▼                                                                       │
│  [pgvector 코사인 유사도 검색]                                                │
│      │                                                                       │
│      ▼                                                                       │
│  [추천 기사 목록]                                                             │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 7. 인덱스 전략 요약

### 7.1 주요 인덱스

| 테이블 | 인덱스명 | 컬럼 | 용도 |
|--------|----------|------|------|
| article | idx_article_category_date | category_id, write_date DESC | 카테고리별 최신순 |
| article | idx_article_embedding | embedding (HNSW) | 벡터 유사도 검색 |
| article | idx_article_active | id WHERE deleted_at IS NULL | Soft Delete 필터 |
| interaction | idx_interaction_user_like | user_id, date WHERE type='like' | 좋아요 목록 |
| stockprice | idx_stockprice_stock_latest | stock_id, recorded_at DESC | 최신 시세 |

### 7.2 인덱스 유지보수

```sql
-- 인덱스 상태 확인
SELECT
    schemaname,
    tablename,
    indexname,
    pg_size_pretty(pg_relation_size(indexrelid)) as index_size
FROM pg_indexes
WHERE schemaname = 'public'
ORDER BY pg_relation_size(indexrelid) DESC;

-- 미사용 인덱스 확인
SELECT
    relname as table_name,
    indexrelname as index_name,
    idx_scan as number_of_scans
FROM pg_stat_user_indexes
WHERE idx_scan = 0
  AND indexrelname NOT LIKE 'pk_%'
ORDER BY relname, indexrelname;

-- 인덱스 재구성 (VACUUM 후)
REINDEX INDEX CONCURRENTLY idx_article_embedding;
```

---

## 8. 커넥션 풀 가이드라인

### 8.1 Django 설정

```python
# settings.py
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': 'ssafy_news',
        'USER': 'app_user',
        'PASSWORD': os.environ.get('DB_PASSWORD'),
        'HOST': 'db.example.com',
        'PORT': '5432',
        'CONN_MAX_AGE': 60,  # 커넥션 재사용 시간 (초)
        'CONN_HEALTH_CHECKS': True,  # Django 4.1+
        'OPTIONS': {
            'connect_timeout': 10,
            'options': '-c statement_timeout=30000',  # 30초 쿼리 타임아웃
        },
    },
    'replica': {  # 읽기 전용 복제본
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': 'ssafy_news',
        'USER': 'readonly_user',
        'PASSWORD': os.environ.get('DB_REPLICA_PASSWORD'),
        'HOST': 'db-replica.example.com',
        'PORT': '5432',
        'CONN_MAX_AGE': 60,
    }
}

# 읽기 전용 쿼리 라우팅
DATABASE_ROUTERS = ['config.routers.ReadReplicaRouter']
```

### 8.2 PostgreSQL 설정

```ini
# postgresql.conf
max_connections = 200
shared_buffers = 4GB
effective_cache_size = 12GB
maintenance_work_mem = 1GB
checkpoint_completion_target = 0.9
wal_buffers = 64MB
default_statistics_target = 100
random_page_cost = 1.1
effective_io_concurrency = 200
work_mem = 20MB
min_wal_size = 1GB
max_wal_size = 4GB
max_worker_processes = 8
max_parallel_workers_per_gather = 4
max_parallel_workers = 8
max_parallel_maintenance_workers = 4
```

---

## 9. 마이그레이션 명령어

```bash
# 마이그레이션 파일 생성
python manage.py makemigrations mynews

# 마이그레이션 적용
python manage.py migrate

# 마이그레이션 상태 확인
python manage.py showmigrations

# 특정 마이그레이션으로 롤백
python manage.py migrate mynews 0001

# SQL 확인 (마이그레이션 적용 전)
python manage.py sqlmigrate mynews 0002
```

---

## 10. 백업 및 복구

### 10.1 백업 전략

```bash
# 일간 증분 백업 (pg_dump)
pg_dump -h localhost -U app_user -d ssafy_news \
    --format=custom \
    --compress=9 \
    -f /backup/daily/ssafy_news_$(date +%Y%m%d).dump

# 주간 전체 백업
pg_basebackup -h localhost -U replication_user \
    -D /backup/weekly/base_$(date +%Y%m%d) \
    -Ft -z -P

# WAL 아카이빙 (연속 백업)
archive_command = 'cp %p /archive/wal/%f'
```

### 10.2 복구 절차

```bash
# pg_dump 복구
pg_restore -h localhost -U app_user -d ssafy_news \
    -c --if-exists \
    /backup/daily/ssafy_news_20260206.dump

# Point-in-Time Recovery (PITR)
# recovery.conf 설정 후 PostgreSQL 재시작
restore_command = 'cp /archive/wal/%f %p'
recovery_target_time = '2026-02-06 14:00:00'
```

---

## 11. 문서 버전 이력

| 버전 | 날짜 | 변경 내용 |
|------|------|----------|
| v1.0.0 | 2026-02-06 | 초기 문서 작성 |
| v1.1.0 | 2026-02-06 | 정규화, 모델 추가 |
| v2.0.0 | 2026-02-06 | Soft Delete, 감사 테이블, 파티셔닝, 커넥션 풀 가이드 추가 |
