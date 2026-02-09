# SSAFY Custom News - API & DTO 명세서

## 문서 정보

| 항목 | 내용 |
|------|------|
| **문서 버전** | v2.0.0 |
| **최종 수정일** | 2026-02-06 |
| **Base URL** | `http://localhost:8000/api/v1` |
| **인증 방식** | JWT (Bearer Token) |
| **API 버전** | v1 |

---

## 1. API 설계 원칙

### 1.1 RESTful 설계 원칙

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         RESTful API 설계 원칙                                │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  1. Resource-Centric URL                                                     │
│     ├─ 명사 기반 리소스 표현                                                  │
│     ├─ 복수형 사용: /articles, /users                                        │
│     └─ 계층 관계: /articles/{id}/comments                                    │
│                                                                              │
│  2. HTTP Method Semantics                                                    │
│     ├─ GET: 조회 (멱등성 보장)                                               │
│     ├─ POST: 생성                                                            │
│     ├─ PUT: 전체 수정                                                        │
│     ├─ PATCH: 부분 수정                                                      │
│     └─ DELETE: 삭제                                                          │
│                                                                              │
│  3. Stateless Communication                                                  │
│     └─ 모든 요청은 독립적, 세션 상태 없음                                     │
│                                                                              │
│  4. HATEOAS (Hypermedia as the Engine of Application State)                 │
│     └─ 응답에 관련 리소스 링크 포함                                           │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 1.2 API 버전 관리

| 항목 | 설명 |
|------|------|
| **버전 표기** | URL Path 방식 (`/api/v1/`) |
| **현재 버전** | v1 |
| **버전 수명** | 최소 12개월 지원 |
| **Deprecation** | 6개월 전 공지 후 지원 중단 |

```
# API 버전별 Base URL
Production: https://api.customnews.ssafy.io/api/v1
Staging:    https://staging-api.customnews.ssafy.io/api/v1
Development: http://localhost:8000/api/v1
```

---

## 2. API 엔드포인트 목록

### 2.1 인증 API (`/api/v1/auth`)

| Method | Endpoint | 설명 | 인증 | Rate Limit |
|--------|----------|------|------|------------|
| POST | `/auth/register` | 회원가입 | X | 5/분 |
| POST | `/auth/login` | 로그인 | X | 10/분 |
| POST | `/auth/logout` | 로그아웃 | O | 30/분 |
| POST | `/auth/token/refresh` | 토큰 갱신 | X | 30/분 |
| POST | `/auth/password/reset` | 비밀번호 재설정 요청 | X | 3/시간 |
| POST | `/auth/password/confirm` | 비밀번호 재설정 확인 | X | 3/시간 |

### 2.2 뉴스 API (`/api/v1/articles`)

| Method | Endpoint | 설명 | 인증 | Rate Limit |
|--------|----------|------|------|------------|
| GET | `/articles` | 뉴스 목록 조회 | 선택 | 100/분 |
| GET | `/articles/{id}` | 뉴스 상세 조회 | 선택 | 100/분 |
| GET | `/articles/search` | 뉴스 검색 | X | 60/분 |
| GET | `/articles/curated` | 큐레이팅 뉴스 | O | 60/분 |
| POST | `/articles` | 기사 작성 (관리자) | O (Admin) | 10/분 |
| GET | `/articles/{id}/stocks` | 관련 종목 조회 | X | 100/분 |

### 2.3 상호작용 API (`/api/v1/articles/{id}/interactions`)

| Method | Endpoint | 설명 | 인증 | Rate Limit |
|--------|----------|------|------|------------|
| POST | `/articles/{id}/like` | 좋아요 추가 | O | 60/분 |
| DELETE | `/articles/{id}/like` | 좋아요 취소 | O | 60/분 |
| GET | `/articles/{id}/like` | 좋아요 상태 확인 | O | 100/분 |

### 2.4 AI 챗봇 API (`/api/v1/chat`)

| Method | Endpoint | 설명 | 인증 | Rate Limit |
|--------|----------|------|------|------------|
| POST | `/chat/messages` | 전역 챗봇 메시지 (SSE) | O | 10/분 |
| POST | `/chat/articles/{id}/messages` | 기사 기반 챗봇 (SSE) | O | 10/분 |
| GET | `/chat/sessions` | 세션 목록 조회 | O | 60/분 |
| GET | `/chat/sessions/{id}` | 세션 상세 조회 | O | 60/분 |
| DELETE | `/chat/sessions/{id}` | 세션 삭제 (Soft Delete) | O | 30/분 |

### 2.5 시장 정보 API (`/api/v1/market`)

| Method | Endpoint | 설명 | 인증 | Rate Limit |
|--------|----------|------|------|------------|
| GET | `/market/indices` | 시장 지수 조회 | X | 100/분 |
| GET | `/market/trending` | 트렌드 종목 조회 | X | 60/분 |
| GET | `/market/stocks/{symbol}` | 종목 상세 조회 | X | 100/분 |

### 2.6 대시보드 API (`/api/v1/dashboard`)

| Method | Endpoint | 설명 | 인증 | Rate Limit |
|--------|----------|------|------|------------|
| GET | `/dashboard` | 사용자 대시보드 | O | 30/분 |
| GET | `/dashboard/stats` | 통계 데이터 | O | 30/분 |

### 2.7 헬스체크 API

| Method | Endpoint | 설명 | 인증 | Rate Limit |
|--------|----------|------|------|------------|
| GET | `/health` | 서버 상태 확인 | X | 무제한 |
| GET | `/health/ready` | 서비스 준비 상태 | X | 무제한 |
| GET | `/health/live` | 서비스 생존 상태 | X | 무제한 |

---

## 3. 공통 응답 형식

### 3.1 성공 응답 (단일 리소스)

```json
{
  "success": true,
  "data": {
    "id": 1,
    "type": "article",
    "attributes": {
      "title": "삼성전자, AI 반도체 투자 확대 발표",
      "writer": "홍길동 기자",
      "created_at": "2026-02-06T10:30:00Z"
    },
    "relationships": {
      "category": {
        "data": { "type": "category", "id": 3 }
      },
      "source": {
        "data": { "type": "source", "id": 1 }
      }
    },
    "_links": {
      "self": { "href": "/api/v1/articles/1" },
      "like": { "href": "/api/v1/articles/1/like", "method": "POST" },
      "related_stocks": { "href": "/api/v1/articles/1/stocks" },
      "category": { "href": "/api/v1/categories/3" }
    }
  },
  "meta": {
    "request_id": "req_abc123def456",
    "timestamp": "2026-02-06T10:30:05.123Z"
  }
}
```

### 3.2 성공 응답 (컬렉션 + 페이지네이션)

```json
{
  "success": true,
  "data": [
    {
      "id": 1,
      "type": "article",
      "attributes": { ... }
    }
  ],
  "pagination": {
    "type": "cursor",
    "next_cursor": "eyJpZCI6MTAsImNyZWF0ZWRfYXQiOiIyMDI2LTAyLTA2VDEwOjAwOjAwWiJ9",
    "prev_cursor": null,
    "has_next": true,
    "has_prev": false,
    "total_count": 1234,
    "page_size": 20
  },
  "_links": {
    "self": { "href": "/api/v1/articles?cursor=current" },
    "next": { "href": "/api/v1/articles?cursor=eyJpZCI6..." },
    "prev": null,
    "first": { "href": "/api/v1/articles" }
  },
  "meta": {
    "request_id": "req_abc123def456",
    "timestamp": "2026-02-06T10:30:05.123Z"
  }
}
```

### 3.3 에러 응답

```json
{
  "success": false,
  "error": {
    "code": "ARTICLE_NOT_FOUND",
    "message": "요청한 기사를 찾을 수 없습니다.",
    "details": [
      {
        "field": "article_id",
        "code": "INVALID_ID",
        "message": "ID 999999에 해당하는 기사가 존재하지 않습니다."
      }
    ],
    "help_url": "https://docs.customnews.ssafy.io/errors/ARTICLE_NOT_FOUND"
  },
  "meta": {
    "request_id": "req_xyz789ghi012",
    "timestamp": "2026-02-06T10:30:05.123Z"
  }
}
```

### 3.4 HTTP 상태 코드

| 코드 | 상태 | 설명 | 사용 상황 |
|------|------|------|----------|
| 200 | OK | 성공 | GET, PUT, PATCH 성공 |
| 201 | Created | 생성 성공 | POST로 리소스 생성 |
| 204 | No Content | 성공 (본문 없음) | DELETE 성공 |
| 400 | Bad Request | 잘못된 요청 | 유효성 검증 실패 |
| 401 | Unauthorized | 인증 필요 | 토큰 없음/만료 |
| 403 | Forbidden | 권한 없음 | 접근 권한 부족 |
| 404 | Not Found | 리소스 없음 | 존재하지 않는 리소스 |
| 409 | Conflict | 충돌 | 중복 리소스, 상태 충돌 |
| 422 | Unprocessable Entity | 처리 불가 | 비즈니스 로직 오류 |
| 429 | Too Many Requests | 요청 제한 초과 | Rate Limit 초과 |
| 500 | Internal Server Error | 서버 오류 | 예상치 못한 오류 |
| 502 | Bad Gateway | 게이트웨이 오류 | 외부 서비스 오류 |
| 503 | Service Unavailable | 서비스 불가 | 유지보수, 과부하 |

---

## 4. 페이지네이션 전략

### 4.1 Cursor 기반 페이지네이션 (기본)

**사용 이유:**
- 실시간 데이터 삽입/삭제 시 일관된 결과
- 대용량 데이터셋에서 성능 우수
- "이전 페이지로 갔다가 다음 페이지" 시 중복/누락 방지

**요청:**
```
GET /api/v1/articles?cursor=eyJpZCI6MTB9&limit=20&sort=-created_at
```

**Query Parameters:**

| 파라미터 | 타입 | 필수 | 기본값 | 설명 |
|----------|------|------|--------|------|
| cursor | string | X | null | Base64 인코딩된 커서 |
| limit | int | X | 20 | 페이지 크기 (최대 100) |
| sort | string | X | -created_at | 정렬 기준 (-: 내림차순) |

**Cursor 구조:**
```json
// Base64 디코딩 결과
{
  "id": 10,
  "created_at": "2026-02-06T10:00:00Z",
  "sort_field": "created_at",
  "direction": "desc"
}
```

### 4.2 Offset 기반 페이지네이션 (검색용)

**사용 상황:**
- 검색 결과 (전체 페이지 수 표시 필요)
- 관리자 페이지 (특정 페이지로 바로 이동)

**요청:**
```
GET /api/v1/articles/search?q=삼성전자&page=3&per_page=20
```

**응답:**
```json
{
  "pagination": {
    "type": "offset",
    "current_page": 3,
    "per_page": 20,
    "total_pages": 15,
    "total_count": 287
  }
}
```

---

## 5. API 상세 명세

### 5.1 회원가입

**`POST /api/v1/auth/register`**

**Request Body:**
```json
{
  "email": "user@example.com",
  "password": "SecureP@ss123",
  "password_confirm": "SecureP@ss123",
  "nickname": "뉴스러버"
}
```

**Validation Rules:**
| 필드 | 규칙 |
|------|------|
| email | 이메일 형식, 최대 254자, 고유값 |
| password | 8자 이상, 대/소문자, 숫자, 특수문자 포함 |
| password_confirm | password와 동일 |
| nickname | 2-20자, 한글/영문/숫자 |

**Response (201 Created):**
```json
{
  "success": true,
  "data": {
    "id": 123,
    "type": "user",
    "attributes": {
      "email": "user@example.com",
      "nickname": "뉴스러버",
      "created_at": "2026-02-06T10:00:00Z"
    }
  },
  "message": "회원가입이 완료되었습니다. 이메일을 확인해주세요."
}
```

**Error Response (400 Bad Request):**
```json
{
  "success": false,
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "입력값이 유효하지 않습니다.",
    "details": [
      {
        "field": "password",
        "code": "PASSWORD_TOO_WEAK",
        "message": "비밀번호는 8자 이상이며, 대문자, 소문자, 숫자, 특수문자를 포함해야 합니다."
      }
    ]
  }
}
```

---

### 5.2 로그인

**`POST /api/v1/auth/login`**

**Request Body:**
```json
{
  "email": "user@example.com",
  "password": "SecureP@ss123"
}
```

**Response (200 OK):**
```json
{
  "success": true,
  "data": {
    "access_token": "eyJhbGciOiJIUzI1NiIs...",
    "refresh_token": "eyJhbGciOiJIUzI1NiIs...",
    "token_type": "Bearer",
    "expires_in": 900,
    "refresh_expires_in": 604800,
    "user": {
      "id": 123,
      "email": "user@example.com",
      "nickname": "뉴스러버",
      "role": "user"
    }
  }
}
```

**Error Response (401 Unauthorized):**
```json
{
  "success": false,
  "error": {
    "code": "INVALID_CREDENTIALS",
    "message": "이메일 또는 비밀번호가 올바르지 않습니다.",
    "details": [
      {
        "code": "LOGIN_ATTEMPTS_REMAINING",
        "message": "로그인 시도 가능 횟수: 3회"
      }
    ]
  }
}
```

**Error Response (423 Locked):**
```json
{
  "success": false,
  "error": {
    "code": "ACCOUNT_LOCKED",
    "message": "계정이 일시적으로 잠겼습니다.",
    "details": [
      {
        "code": "UNLOCK_TIME",
        "message": "5분 후에 다시 시도해주세요.",
        "unlock_at": "2026-02-06T10:35:00Z"
      }
    ]
  }
}
```

---

### 5.3 뉴스 목록 조회

**`GET /api/v1/articles`**

**Query Parameters:**

| 파라미터 | 타입 | 필수 | 기본값 | 설명 |
|----------|------|------|--------|------|
| category | string | X | null | 카테고리 필터 (slug) |
| sort | string | X | -created_at | 정렬: created_at, -created_at, view_count, -view_count, like_count |
| cursor | string | X | null | 페이지네이션 커서 |
| limit | int | X | 20 | 페이지 크기 (1-100) |

**Request Example:**
```
GET /api/v1/articles?category=economy&sort=-created_at&limit=20
```

**Response (200 OK):**
```json
{
  "success": true,
  "data": [
    {
      "id": 1,
      "type": "article",
      "attributes": {
        "title": "삼성전자, AI 반도체 투자 확대 발표",
        "summary": "삼성전자가 AI 반도체 분야에 대규모 투자를 발표했다...",
        "writer": "홍길동 기자",
        "created_at": "2026-02-06T10:30:00Z",
        "image_url": "https://cdn.customnews.ssafy.io/images/article1.jpg",
        "view_count": 1234,
        "like_count": 52,
        "is_liked": true
      },
      "relationships": {
        "category": {
          "data": { "type": "category", "id": 3, "name": "경제", "slug": "economy" }
        },
        "source": {
          "data": { "type": "source", "id": 1, "name": "연합뉴스", "logo_url": "https://..." }
        },
        "keywords": {
          "data": [
            { "type": "keyword", "id": 10, "name": "삼성전자" },
            { "type": "keyword", "id": 15, "name": "AI" }
          ]
        }
      },
      "_links": {
        "self": { "href": "/api/v1/articles/1" },
        "like": { "href": "/api/v1/articles/1/like", "method": "POST" },
        "stocks": { "href": "/api/v1/articles/1/stocks" }
      }
    }
  ],
  "pagination": {
    "type": "cursor",
    "next_cursor": "eyJpZCI6MjAsImNyZWF0ZWRfYXQiOiIyMDI2LTAyLTA2VDA5OjAwOjAwWiJ9",
    "has_next": true,
    "has_prev": false,
    "total_count": 1234,
    "page_size": 20
  },
  "_links": {
    "self": { "href": "/api/v1/articles?category=economy&limit=20" },
    "next": { "href": "/api/v1/articles?category=economy&cursor=eyJpZCI6...&limit=20" }
  }
}
```

---

### 5.4 뉴스 상세 조회

**`GET /api/v1/articles/{id}`**

**Path Parameters:**

| 파라미터 | 타입 | 필수 | 설명 |
|----------|------|------|------|
| id | int | O | 기사 ID |

**Response (200 OK):**
```json
{
  "success": true,
  "data": {
    "id": 1,
    "type": "article",
    "attributes": {
      "title": "삼성전자, AI 반도체 투자 확대 발표",
      "writer": "홍길동 기자",
      "created_at": "2026-02-06T10:30:00Z",
      "content": "삼성전자가 AI 반도체 분야에 대규모 투자를 발표했다. 삼성전자는 ...",
      "original_url": "https://news.example.com/article/12345",
      "image_url": "https://cdn.customnews.ssafy.io/images/article1.jpg",
      "view_count": 1235,
      "like_count": 52,
      "is_liked": true
    },
    "relationships": {
      "category": {
        "data": { "type": "category", "id": 3, "name": "경제", "slug": "economy" }
      },
      "source": {
        "data": { "type": "source", "id": 1, "name": "연합뉴스", "logo_url": "https://..." }
      },
      "keywords": {
        "data": [
          { "type": "keyword", "id": 10, "name": "삼성전자" },
          { "type": "keyword", "id": 15, "name": "AI" },
          { "type": "keyword", "id": 22, "name": "반도체" }
        ]
      },
      "related_articles": {
        "data": [
          { "type": "article", "id": 5, "title": "반도체 산업 전망..." }
        ]
      }
    },
    "_links": {
      "self": { "href": "/api/v1/articles/1" },
      "like": { "href": "/api/v1/articles/1/like", "method": "POST" },
      "unlike": { "href": "/api/v1/articles/1/like", "method": "DELETE" },
      "chat": { "href": "/api/v1/chat/articles/1/messages", "method": "POST" },
      "stocks": { "href": "/api/v1/articles/1/stocks" },
      "category": { "href": "/api/v1/categories/3" }
    }
  }
}
```

---

### 5.5 뉴스 검색

**`GET /api/v1/articles/search`**

**Query Parameters:**

| 파라미터 | 타입 | 필수 | 기본값 | 설명 |
|----------|------|------|--------|------|
| q | string | O | - | 검색어 (2자 이상) |
| category | string | X | null | 카테고리 필터 |
| date_from | date | X | null | 시작일 (YYYY-MM-DD) |
| date_to | date | X | null | 종료일 (YYYY-MM-DD) |
| page | int | X | 1 | 페이지 번호 |
| per_page | int | X | 20 | 페이지 크기 (최대 100) |

**Request Example:**
```
GET /api/v1/articles/search?q=삼성전자&category=economy&date_from=2026-01-01&page=1
```

**Response (200 OK):**
```json
{
  "success": true,
  "data": [
    {
      "id": 1,
      "type": "article",
      "attributes": {
        "title": "삼성전자, AI 반도체 투자 확대 발표",
        "title_highlight": "<mark>삼성전자</mark>, AI 반도체 투자 확대 발표",
        "content_highlight": "...<mark>삼성전자</mark>가 AI 반도체 분야에 대규모 투자를...",
        "writer": "홍길동 기자",
        "created_at": "2026-02-06T10:30:00Z",
        "relevance_score": 15.234
      },
      "relationships": {
        "category": {
          "data": { "type": "category", "id": 3, "name": "경제" }
        },
        "keywords": {
          "data": [
            { "type": "keyword", "name": "삼성전자" },
            { "type": "keyword", "name": "AI" }
          ]
        }
      }
    }
  ],
  "pagination": {
    "type": "offset",
    "current_page": 1,
    "per_page": 20,
    "total_pages": 5,
    "total_count": 87
  },
  "meta": {
    "search_query": "삼성전자",
    "search_time_ms": 45,
    "filters_applied": ["category=economy", "date_from=2026-01-01"]
  }
}
```

---

### 5.6 큐레이팅 뉴스

**`GET /api/v1/articles/curated`**

**Query Parameters:**

| 파라미터 | 타입 | 필수 | 기본값 | 설명 |
|----------|------|------|--------|------|
| algorithm | string | X | cosine | 추천 알고리즘 |
| category | string | X | null | 카테고리 필터 |
| cursor | string | X | null | 페이지네이션 커서 |
| limit | int | X | 20 | 페이지 크기 |

**Algorithm Options:**

| 값 | 설명 | 특징 |
|----|------|------|
| cosine | 코사인 유사도 | 벡터 임베딩 기반, 가장 정확 |
| keyword | 키워드 매칭 | 사용자 관심 키워드 기반 |
| category | 카테고리 선호도 | 카테고리별 좋아요 비율 |
| hybrid | 하이브리드 | cosine + keyword 결합 |

**Response (200 OK):**
```json
{
  "success": true,
  "data": [...],
  "meta": {
    "algorithm": "cosine",
    "user_profile_updated_at": "2026-02-06T09:00:00Z",
    "recommendation_reason": "최근 'AI', '반도체' 키워드에 관심을 보이셨습니다."
  }
}
```

---

### 5.7 좋아요 추가/취소

**`POST /api/v1/articles/{id}/like`**

**Response (201 Created):**
```json
{
  "success": true,
  "data": {
    "article_id": 1,
    "is_liked": true,
    "like_count": 53
  },
  "message": "좋아요를 눌렀습니다."
}
```

**`DELETE /api/v1/articles/{id}/like`**

**Response (200 OK):**
```json
{
  "success": true,
  "data": {
    "article_id": 1,
    "is_liked": false,
    "like_count": 52
  },
  "message": "좋아요를 취소했습니다."
}
```

---

### 5.8 AI 챗봇 (SSE Streaming)

**`POST /api/v1/chat/messages`** (전역 챗봇)
**`POST /api/v1/chat/articles/{id}/messages`** (기사 기반 챗봇)

**Request Headers:**
```
Accept: text/event-stream
Content-Type: application/json
Authorization: Bearer <access_token>
```

**Request Body:**
```json
{
  "message": "최근 삼성전자 관련 뉴스 알려줘",
  "session_id": null,
  "context": {
    "page": "main",
    "article_id": null
  }
}
```

**SSE Response Stream:**
```
event: session_created
data: {"session_id": 456, "title": "삼성전자 관련 뉴스"}

event: token
data: {"content": "최근"}

event: token
data: {"content": " 삼성전자"}

event: token
data: {"content": " 관련"}

event: token
data: {"content": " 뉴스를"}

event: token
data: {"content": " 알려드릴게요!"}

event: token
data: {"content": "\n\n"}

event: reference
data: {"type": "article", "id": 1, "title": "삼성전자, AI 반도체 투자 확대", "url": "/api/v1/articles/1"}

event: reference
data: {"type": "article", "id": 5, "title": "삼성전자 실적 발표", "url": "/api/v1/articles/5"}

event: done
data: {"message_id": 789, "total_tokens": 156, "confidence": 0.92, "finish_reason": "stop"}
```

**SSE Event Types:**

| Event | 설명 | Data 형식 |
|-------|------|----------|
| session_created | 새 세션 생성 시 | `{session_id, title}` |
| token | 응답 토큰 스트리밍 | `{content}` |
| reference | 참조 기사 정보 | `{type, id, title, url}` |
| thinking | 생각 중 표시 (옵션) | `{status}` |
| error | 에러 발생 | `{code, message}` |
| done | 응답 완료 | `{message_id, total_tokens, confidence, finish_reason}` |

**Error Event:**
```
event: error
data: {"code": "RATE_LIMIT_EXCEEDED", "message": "일일 채팅 한도를 초과했습니다. 내일 다시 시도해주세요."}
```

**Non-Streaming Response (Accept: application/json):**
```json
{
  "success": true,
  "data": {
    "session_id": 456,
    "message_id": 789,
    "content": "최근 삼성전자 관련 뉴스를 알려드릴게요!\n\n1. 삼성전자, AI 반도체 투자 확대...",
    "confidence": 0.92,
    "referenced_articles": [
      {
        "id": 1,
        "title": "삼성전자, AI 반도체 투자 확대",
        "url": "/api/v1/articles/1"
      }
    ]
  }
}
```

---

### 5.9 대화 세션 관리

**`GET /api/v1/chat/sessions`**

**Query Parameters:**

| 파라미터 | 타입 | 필수 | 기본값 | 설명 |
|----------|------|------|--------|------|
| cursor | string | X | null | 페이지네이션 커서 |
| limit | int | X | 20 | 페이지 크기 |

**Response (200 OK):**
```json
{
  "success": true,
  "data": [
    {
      "id": 456,
      "type": "chat_session",
      "attributes": {
        "title": "삼성전자 관련 뉴스",
        "message_count": 5,
        "last_message_preview": "최근 삼성전자 관련 뉴스를...",
        "created_at": "2026-02-06T10:00:00Z",
        "updated_at": "2026-02-06T10:30:00Z"
      },
      "_links": {
        "self": { "href": "/api/v1/chat/sessions/456" },
        "messages": { "href": "/api/v1/chat/sessions/456/messages" },
        "continue": { "href": "/api/v1/chat/messages", "method": "POST" },
        "delete": { "href": "/api/v1/chat/sessions/456", "method": "DELETE" }
      }
    }
  ]
}
```

**`GET /api/v1/chat/sessions/{id}`**

**Response (200 OK):**
```json
{
  "success": true,
  "data": {
    "id": 456,
    "type": "chat_session",
    "attributes": {
      "title": "삼성전자 관련 뉴스",
      "created_at": "2026-02-06T10:00:00Z"
    },
    "messages": [
      {
        "id": 788,
        "role": "user",
        "content": "삼성전자 최근 뉴스 알려줘",
        "created_at": "2026-02-06T10:00:00Z"
      },
      {
        "id": 789,
        "role": "assistant",
        "content": "최근 삼성전자 관련 뉴스를 알려드릴게요...",
        "confidence": 0.92,
        "referenced_articles": [...],
        "created_at": "2026-02-06T10:00:05Z"
      }
    ]
  }
}
```

**`DELETE /api/v1/chat/sessions/{id}`**

**Response (204 No Content)**

---

### 5.10 시장 정보 조회

**`GET /api/v1/market/indices`**

**Response (200 OK):**
```json
{
  "success": true,
  "data": [
    {
      "symbol": "SPX",
      "name": "S&P 500 Futures",
      "price": 5864.50,
      "change": 35.20,
      "change_percent": 0.60,
      "currency": "USD",
      "updated_at": "2026-02-06T10:00:00Z"
    },
    {
      "symbol": "KOSPI",
      "name": "코스피",
      "price": 2650.32,
      "change": -12.45,
      "change_percent": -0.47,
      "currency": "KRW",
      "updated_at": "2026-02-06T10:00:00Z"
    }
  ],
  "meta": {
    "market_status": "open",
    "next_update": "2026-02-06T10:01:00Z"
  }
}
```

**`GET /api/v1/market/trending`**

**Query Parameters:**

| 파라미터 | 타입 | 필수 | 기본값 | 설명 |
|----------|------|------|--------|------|
| market | string | X | ALL | 시장 필터 (KOSPI, NASDAQ, NYSE) |
| limit | int | X | 10 | 조회 개수 (최대 50) |

**Response (200 OK):**
```json
{
  "success": true,
  "data": [
    {
      "symbol": "005930",
      "name": "삼성전자",
      "market": "KOSPI",
      "price": 72500,
      "change_percent": 2.33,
      "volume": 15234567,
      "related_article_count": 15,
      "trending_reason": "AI 반도체 투자 발표",
      "logo_url": "https://..."
    }
  ]
}
```

**`GET /api/v1/articles/{id}/stocks`**

**Response (200 OK):**
```json
{
  "success": true,
  "data": [
    {
      "symbol": "005930",
      "name": "삼성전자",
      "market": "KOSPI",
      "price": 72500,
      "change_percent": 2.33,
      "sentiment": "positive",
      "relevance_score": 0.95,
      "mention_context": "삼성전자가 AI 반도체 분야에 투자를 발표...",
      "logo_url": "https://..."
    }
  ]
}
```

---

### 5.11 대시보드 조회

**`GET /api/v1/dashboard`**

**Response (200 OK):**
```json
{
  "success": true,
  "data": {
    "category_preferences": {
      "경제": { "count": 15, "percentage": 45.5 },
      "IT_과학": { "count": 10, "percentage": 30.3 },
      "정치": { "count": 5, "percentage": 15.2 },
      "사회일반": { "count": 3, "percentage": 9.0 }
    },
    "keyword_preferences": {
      "삼성전자": 8,
      "AI": 6,
      "반도체": 5,
      "테슬라": 3,
      "주가": 2
    },
    "reading_history": {
      "2026-02-01": 3,
      "2026-02-02": 5,
      "2026-02-03": 2,
      "2026-02-04": 7,
      "2026-02-05": 4,
      "2026-02-06": 8
    },
    "liked_articles": [
      {
        "id": 1,
        "title": "삼성전자, AI 반도체 투자 확대 발표",
        "category": "경제",
        "liked_at": "2026-02-06T10:30:00Z"
      }
    ],
    "chat_stats": {
      "total_sessions": 15,
      "total_messages": 87,
      "this_month_usage": 42,
      "monthly_limit": 1000
    }
  },
  "meta": {
    "data_range": {
      "from": "2026-01-07",
      "to": "2026-02-06"
    },
    "last_updated": "2026-02-06T10:30:00Z"
  }
}
```

---

### 5.12 헬스체크

**`GET /api/v1/health`**

**Response (200 OK):**
```json
{
  "status": "healthy",
  "version": "1.0.0",
  "timestamp": "2026-02-06T10:30:00Z",
  "services": {
    "database": { "status": "up", "latency_ms": 5 },
    "elasticsearch": { "status": "up", "latency_ms": 12 },
    "redis": { "status": "up", "latency_ms": 2 },
    "kafka": { "status": "up", "latency_ms": 8 }
  }
}
```

**Response (503 Service Unavailable):**
```json
{
  "status": "unhealthy",
  "version": "1.0.0",
  "timestamp": "2026-02-06T10:30:00Z",
  "services": {
    "database": { "status": "up", "latency_ms": 5 },
    "elasticsearch": { "status": "down", "error": "Connection refused" },
    "redis": { "status": "up", "latency_ms": 2 },
    "kafka": { "status": "up", "latency_ms": 8 }
  }
}
```

---

## 6. 에러 코드 체계

### 6.1 에러 코드 명명 규칙

```
<DOMAIN>_<ERROR_TYPE>

Domain: AUTH, ARTICLE, CHAT, MARKET, SYSTEM
Error Type: NOT_FOUND, INVALID, EXPIRED, LIMIT_EXCEEDED, etc.
```

### 6.2 인증 관련 에러 코드

| 코드 | HTTP | 설명 |
|------|------|------|
| AUTH_INVALID_CREDENTIALS | 401 | 이메일/비밀번호 불일치 |
| AUTH_TOKEN_EXPIRED | 401 | Access Token 만료 |
| AUTH_TOKEN_INVALID | 401 | 유효하지 않은 토큰 |
| AUTH_REFRESH_EXPIRED | 401 | Refresh Token 만료 |
| AUTH_ACCOUNT_LOCKED | 423 | 계정 잠금 상태 |
| AUTH_EMAIL_NOT_VERIFIED | 403 | 이메일 미인증 |
| AUTH_PERMISSION_DENIED | 403 | 권한 부족 |

### 6.3 기사 관련 에러 코드

| 코드 | HTTP | 설명 |
|------|------|------|
| ARTICLE_NOT_FOUND | 404 | 기사 없음 |
| ARTICLE_DELETED | 410 | 삭제된 기사 |
| ARTICLE_ALREADY_LIKED | 409 | 이미 좋아요 함 |
| ARTICLE_NOT_LIKED | 409 | 좋아요 하지 않음 |

### 6.4 채팅 관련 에러 코드

| 코드 | HTTP | 설명 |
|------|------|------|
| CHAT_SESSION_NOT_FOUND | 404 | 세션 없음 |
| CHAT_RATE_LIMIT_MINUTE | 429 | 분당 요청 제한 초과 |
| CHAT_RATE_LIMIT_DAILY | 429 | 일일 요청 제한 초과 |
| CHAT_RATE_LIMIT_MONTHLY | 429 | 월간 요청 제한 초과 |
| CHAT_AI_UNAVAILABLE | 503 | AI 서비스 불가 |
| CHAT_CONTEXT_TOO_LONG | 400 | 컨텍스트 길이 초과 |

### 6.5 시스템 에러 코드

| 코드 | HTTP | 설명 |
|------|------|------|
| SYSTEM_INTERNAL_ERROR | 500 | 내부 서버 오류 |
| SYSTEM_DATABASE_ERROR | 500 | 데이터베이스 오류 |
| SYSTEM_EXTERNAL_API_ERROR | 502 | 외부 API 오류 |
| SYSTEM_SERVICE_UNAVAILABLE | 503 | 서비스 일시 중단 |
| SYSTEM_RATE_LIMIT_EXCEEDED | 429 | 전역 Rate Limit 초과 |

### 6.6 유효성 검증 에러 코드

| 코드 | HTTP | 설명 |
|------|------|------|
| VALIDATION_REQUIRED | 400 | 필수 필드 누락 |
| VALIDATION_TYPE_ERROR | 400 | 타입 불일치 |
| VALIDATION_MIN_LENGTH | 400 | 최소 길이 미달 |
| VALIDATION_MAX_LENGTH | 400 | 최대 길이 초과 |
| VALIDATION_INVALID_FORMAT | 400 | 형식 불일치 |
| VALIDATION_OUT_OF_RANGE | 400 | 범위 초과 |

---

## 7. 인증 헤더

### 7.1 JWT 토큰 사용

```http
Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
```

### 7.2 토큰 구조

**Access Token Payload:**
```json
{
  "sub": "123",
  "email": "user@example.com",
  "role": "user",
  "iat": 1707206400,
  "exp": 1707207300,
  "jti": "unique-token-id"
}
```

**Refresh Token Payload:**
```json
{
  "sub": "123",
  "type": "refresh",
  "iat": 1707206400,
  "exp": 1707811200,
  "jti": "unique-refresh-token-id"
}
```

### 7.3 토큰 갱신

**`POST /api/v1/auth/token/refresh`**

**Request Body:**
```json
{
  "refresh_token": "eyJhbGciOiJIUzI1NiIs..."
}
```

**Response (200 OK):**
```json
{
  "success": true,
  "data": {
    "access_token": "eyJhbGciOiJIUzI1NiIs...",
    "token_type": "Bearer",
    "expires_in": 900
  }
}
```

---

## 8. Rate Limiting

### 8.1 Rate Limit 정책

| 구분 | 제한 | 윈도우 |
|------|------|--------|
| 전역 (비인증) | 100 req | 1분 |
| 전역 (인증) | 200 req | 1분 |
| 로그인 시도 | 10 req | 1분 |
| 회원가입 | 5 req | 1분 |
| AI 채팅 | 10 req | 1분 |
| AI 채팅 (일일) | 100 req | 24시간 |
| AI 채팅 (월간) | 1000 req | 30일 |

### 8.2 Rate Limit 응답 헤더

```http
X-RateLimit-Limit: 100
X-RateLimit-Remaining: 95
X-RateLimit-Reset: 1707207360
X-RateLimit-Window: 60
```

### 8.3 Rate Limit 초과 응답

```json
{
  "success": false,
  "error": {
    "code": "SYSTEM_RATE_LIMIT_EXCEEDED",
    "message": "요청 한도를 초과했습니다. 잠시 후 다시 시도해주세요.",
    "details": [
      {
        "retry_after": 45,
        "limit": 100,
        "window": "1 minute"
      }
    ]
  }
}
```

---

## 9. DTO 명세 (Backend)

### 9.1 Request DTOs

#### ArticleListRequestSerializer

```python
class ArticleListRequestSerializer(serializers.Serializer):
    """기사 목록 조회 요청 DTO"""

    category = serializers.SlugRelatedField(
        queryset=Category.objects.all(),
        slug_field='slug',
        required=False,
        allow_null=True,
        help_text="카테고리 slug (예: economy, tech)"
    )
    sort = serializers.ChoiceField(
        choices=['created_at', '-created_at', 'view_count', '-view_count', 'like_count', '-like_count'],
        default='-created_at',
        help_text="정렬 기준 (-: 내림차순)"
    )
    cursor = serializers.CharField(
        required=False,
        allow_null=True,
        help_text="Base64 인코딩된 커서"
    )
    limit = serializers.IntegerField(
        default=20,
        min_value=1,
        max_value=100,
        help_text="페이지 크기"
    )

    def validate_cursor(self, value):
        """커서 디코딩 및 유효성 검증"""
        if value is None:
            return None
        try:
            decoded = base64.b64decode(value).decode('utf-8')
            cursor_data = json.loads(decoded)
            required_keys = ['id', 'created_at']
            if not all(key in cursor_data for key in required_keys):
                raise serializers.ValidationError("유효하지 않은 커서입니다.")
            return cursor_data
        except (ValueError, json.JSONDecodeError):
            raise serializers.ValidationError("유효하지 않은 커서 형식입니다.")
```

#### ArticleSearchRequestSerializer

```python
class ArticleSearchRequestSerializer(serializers.Serializer):
    """기사 검색 요청 DTO"""

    q = serializers.CharField(
        required=True,
        min_length=2,
        max_length=200,
        help_text="검색어 (2자 이상)"
    )
    category = serializers.SlugRelatedField(
        queryset=Category.objects.all(),
        slug_field='slug',
        required=False,
        allow_null=True
    )
    date_from = serializers.DateField(
        required=False,
        allow_null=True,
        help_text="시작일 (YYYY-MM-DD)"
    )
    date_to = serializers.DateField(
        required=False,
        allow_null=True,
        help_text="종료일 (YYYY-MM-DD)"
    )
    page = serializers.IntegerField(
        default=1,
        min_value=1,
        help_text="페이지 번호"
    )
    per_page = serializers.IntegerField(
        default=20,
        min_value=1,
        max_value=100,
        help_text="페이지 크기"
    )

    def validate(self, data):
        """날짜 범위 유효성 검증"""
        date_from = data.get('date_from')
        date_to = data.get('date_to')

        if date_from and date_to and date_from > date_to:
            raise serializers.ValidationError({
                'date_from': '시작일은 종료일보다 이전이어야 합니다.'
            })
        return data
```

#### ChatMessageRequestSerializer

```python
class ChatMessageRequestSerializer(serializers.Serializer):
    """챗봇 메시지 요청 DTO"""

    message = serializers.CharField(
        required=True,
        min_length=1,
        max_length=2000,
        help_text="사용자 메시지"
    )
    session_id = serializers.IntegerField(
        required=False,
        allow_null=True,
        help_text="기존 세션 ID (없으면 새 세션 생성)"
    )
    context = ChatContextSerializer(
        required=False,
        help_text="컨텍스트 정보"
    )

    def validate_session_id(self, value):
        """세션 존재 여부 및 소유권 검증"""
        if value is None:
            return None

        user = self.context.get('request').user
        if not ChatSession.objects.filter(id=value, user=user, deleted_at__isnull=True).exists():
            raise serializers.ValidationError("세션을 찾을 수 없습니다.")
        return value


class ChatContextSerializer(serializers.Serializer):
    """챗봇 컨텍스트 DTO"""

    page = serializers.ChoiceField(
        choices=['main', 'explore', 'curated', 'article_modal'],
        default='main',
        help_text="현재 페이지"
    )
    article_id = serializers.IntegerField(
        required=False,
        allow_null=True,
        help_text="현재 보고 있는 기사 ID"
    )
```

#### UserRegistrationRequestSerializer

```python
class UserRegistrationRequestSerializer(serializers.Serializer):
    """회원가입 요청 DTO"""

    email = serializers.EmailField(
        required=True,
        max_length=254,
        help_text="이메일 주소"
    )
    password = serializers.CharField(
        required=True,
        min_length=8,
        max_length=128,
        write_only=True,
        help_text="비밀번호"
    )
    password_confirm = serializers.CharField(
        required=True,
        write_only=True,
        help_text="비밀번호 확인"
    )
    nickname = serializers.CharField(
        required=True,
        min_length=2,
        max_length=20,
        help_text="닉네임"
    )

    def validate_email(self, value):
        """이메일 중복 검사"""
        if User.objects.filter(email=value.lower()).exists():
            raise serializers.ValidationError("이미 사용 중인 이메일입니다.")
        return value.lower()

    def validate_password(self, value):
        """비밀번호 강도 검증"""
        if not re.search(r'[A-Z]', value):
            raise serializers.ValidationError("대문자를 포함해야 합니다.")
        if not re.search(r'[a-z]', value):
            raise serializers.ValidationError("소문자를 포함해야 합니다.")
        if not re.search(r'\d', value):
            raise serializers.ValidationError("숫자를 포함해야 합니다.")
        if not re.search(r'[!@#$%^&*(),.?":{}|<>]', value):
            raise serializers.ValidationError("특수문자를 포함해야 합니다.")
        return value

    def validate_nickname(self, value):
        """닉네임 유효성 검증"""
        if not re.match(r'^[가-힣a-zA-Z0-9]+$', value):
            raise serializers.ValidationError("한글, 영문, 숫자만 사용 가능합니다.")
        if User.objects.filter(nickname=value).exists():
            raise serializers.ValidationError("이미 사용 중인 닉네임입니다.")
        return value

    def validate(self, data):
        """비밀번호 확인 일치 검증"""
        if data.get('password') != data.get('password_confirm'):
            raise serializers.ValidationError({
                'password_confirm': '비밀번호가 일치하지 않습니다.'
            })
        return data
```

### 9.2 Response DTOs

#### ArticleListResponseSerializer

```python
class ArticleListResponseSerializer(serializers.ModelSerializer):
    """기사 목록 응답 DTO"""

    category = CategorySerializer(read_only=True)
    source = SourceSerializer(read_only=True)
    keywords = KeywordSerializer(many=True, read_only=True)
    is_liked = serializers.SerializerMethodField()
    _links = serializers.SerializerMethodField()

    class Meta:
        model = Article
        fields = [
            'id', 'title', 'summary', 'writer', 'created_at',
            'image_url', 'view_count', 'like_count',
            'category', 'source', 'keywords', 'is_liked', '_links'
        ]

    def get_is_liked(self, obj):
        """좋아요 여부 확인"""
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            return UserArticleInteraction.objects.filter(
                user=request.user,
                article=obj,
                is_liked=True
            ).exists()
        return False

    def get__links(self, obj):
        """HATEOAS 링크 생성"""
        return {
            'self': {'href': f'/api/v1/articles/{obj.id}'},
            'like': {'href': f'/api/v1/articles/{obj.id}/like', 'method': 'POST'},
            'stocks': {'href': f'/api/v1/articles/{obj.id}/stocks'}
        }
```

#### ArticleDetailResponseSerializer

```python
class ArticleDetailResponseSerializer(serializers.ModelSerializer):
    """기사 상세 응답 DTO"""

    category = CategorySerializer(read_only=True)
    source = SourceSerializer(read_only=True)
    keywords = KeywordSerializer(many=True, read_only=True)
    related_articles = serializers.SerializerMethodField()
    is_liked = serializers.SerializerMethodField()
    _links = serializers.SerializerMethodField()

    class Meta:
        model = Article
        fields = [
            'id', 'title', 'writer', 'created_at', 'content',
            'original_url', 'image_url', 'view_count', 'like_count',
            'category', 'source', 'keywords', 'related_articles',
            'is_liked', '_links'
        ]

    def get_related_articles(self, obj):
        """관련 기사 조회 (코사인 유사도 기반)"""
        related = Article.objects.filter(
            deleted_at__isnull=True
        ).exclude(
            id=obj.id
        ).annotate(
            similarity=CosineDistance('embedding', obj.embedding)
        ).order_by('similarity')[:5]

        return RelatedArticleSerializer(related, many=True).data

    def get__links(self, obj):
        """HATEOAS 링크 생성"""
        return {
            'self': {'href': f'/api/v1/articles/{obj.id}'},
            'like': {'href': f'/api/v1/articles/{obj.id}/like', 'method': 'POST'},
            'unlike': {'href': f'/api/v1/articles/{obj.id}/like', 'method': 'DELETE'},
            'chat': {'href': f'/api/v1/chat/articles/{obj.id}/messages', 'method': 'POST'},
            'stocks': {'href': f'/api/v1/articles/{obj.id}/stocks'},
            'category': {'href': f'/api/v1/categories/{obj.category.slug}'}
        }
```

#### PaginatedResponseSerializer

```python
class CursorPaginationSerializer(serializers.Serializer):
    """커서 페이지네이션 응답 DTO"""

    type = serializers.CharField(default='cursor')
    next_cursor = serializers.CharField(allow_null=True)
    prev_cursor = serializers.CharField(allow_null=True)
    has_next = serializers.BooleanField()
    has_prev = serializers.BooleanField()
    total_count = serializers.IntegerField()
    page_size = serializers.IntegerField()


class OffsetPaginationSerializer(serializers.Serializer):
    """오프셋 페이지네이션 응답 DTO"""

    type = serializers.CharField(default='offset')
    current_page = serializers.IntegerField()
    per_page = serializers.IntegerField()
    total_pages = serializers.IntegerField()
    total_count = serializers.IntegerField()
```

#### ErrorResponseSerializer

```python
class ErrorDetailSerializer(serializers.Serializer):
    """에러 상세 정보 DTO"""

    field = serializers.CharField(required=False, allow_null=True)
    code = serializers.CharField()
    message = serializers.CharField()


class ErrorResponseSerializer(serializers.Serializer):
    """에러 응답 DTO"""

    code = serializers.CharField()
    message = serializers.CharField()
    details = ErrorDetailSerializer(many=True, required=False)
    help_url = serializers.URLField(required=False)
```

---

## 10. TypeScript 타입 정의 (Frontend)

### 10.1 공통 타입

```typescript
// types/api.ts

// API 응답 공통 구조
export interface ApiResponse<T> {
  success: boolean;
  data: T;
  meta?: ResponseMeta;
  _links?: HateoasLinks;
}

export interface ApiErrorResponse {
  success: false;
  error: ApiError;
  meta?: ResponseMeta;
}

export interface ApiError {
  code: string;
  message: string;
  details?: ErrorDetail[];
  help_url?: string;
}

export interface ErrorDetail {
  field?: string;
  code: string;
  message: string;
}

export interface ResponseMeta {
  request_id: string;
  timestamp: string;
}

export interface HateoasLinks {
  self: HateoasLink;
  [key: string]: HateoasLink | null;
}

export interface HateoasLink {
  href: string;
  method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE';
}

// 페이지네이션
export interface CursorPagination {
  type: 'cursor';
  next_cursor: string | null;
  prev_cursor: string | null;
  has_next: boolean;
  has_prev: boolean;
  total_count: number;
  page_size: number;
}

export interface OffsetPagination {
  type: 'offset';
  current_page: number;
  per_page: number;
  total_pages: number;
  total_count: number;
}

export type Pagination = CursorPagination | OffsetPagination;

export interface PaginatedResponse<T> extends ApiResponse<T[]> {
  pagination: Pagination;
}
```

### 10.2 기사 타입

```typescript
// types/article.ts

export interface Article {
  id: number;
  type: 'article';
  attributes: ArticleAttributes;
  relationships: ArticleRelationships;
  _links: HateoasLinks;
}

export interface ArticleAttributes {
  title: string;
  summary?: string;
  content?: string;
  writer: string;
  created_at: string;
  original_url?: string;
  image_url: string | null;
  view_count: number;
  like_count: number;
  is_liked: boolean;
}

export interface ArticleRelationships {
  category: {
    data: Category;
  };
  source: {
    data: Source;
  };
  keywords: {
    data: Keyword[];
  };
  related_articles?: {
    data: RelatedArticle[];
  };
}

export interface Category {
  type: 'category';
  id: number;
  name: string;
  slug: string;
}

export interface Source {
  type: 'source';
  id: number;
  name: string;
  logo_url: string | null;
}

export interface Keyword {
  type: 'keyword';
  id: number;
  name: string;
}

export interface RelatedArticle {
  type: 'article';
  id: number;
  title: string;
}

// 검색 결과
export interface ArticleSearchResult extends Article {
  attributes: ArticleAttributes & {
    title_highlight?: string;
    content_highlight?: string;
    relevance_score?: number;
  };
}

// 기사 관련 종목
export interface ArticleStock {
  symbol: string;
  name: string;
  market: string;
  price: number;
  change_percent: number;
  sentiment: 'positive' | 'negative' | 'neutral';
  relevance_score: number;
  mention_context: string;
  logo_url: string | null;
}

// 카테고리 타입
export type ArticleCategorySlug =
  | 'all' | 'tech' | 'health' | 'economy' | 'education'
  | 'international' | 'lifestyle' | 'culture' | 'accident'
  | 'society' | 'industry' | 'sports' | 'welfare'
  | 'travel' | 'entertainment' | 'politics' | 'regional' | 'hobby';
```

### 10.3 채팅 타입

```typescript
// types/chat.ts

export interface ChatSession {
  id: number;
  type: 'chat_session';
  attributes: {
    title: string;
    message_count: number;
    last_message_preview: string;
    created_at: string;
    updated_at: string;
  };
  messages?: ChatMessage[];
  _links: HateoasLinks;
}

export interface ChatMessage {
  id: number;
  role: 'user' | 'assistant' | 'system';
  content: string;
  confidence?: number;
  referenced_articles?: ReferencedArticle[];
  created_at: string;
}

export interface ReferencedArticle {
  id: number;
  title: string;
  url: string;
  category?: string;
}

// SSE 이벤트 타입
export type ChatSSEEvent =
  | SessionCreatedEvent
  | TokenEvent
  | ReferenceEvent
  | ThinkingEvent
  | ErrorEvent
  | DoneEvent;

export interface SessionCreatedEvent {
  type: 'session_created';
  data: {
    session_id: number;
    title: string;
  };
}

export interface TokenEvent {
  type: 'token';
  data: {
    content: string;
  };
}

export interface ReferenceEvent {
  type: 'reference';
  data: ReferencedArticle;
}

export interface ThinkingEvent {
  type: 'thinking';
  data: {
    status: 'start' | 'end';
  };
}

export interface ErrorEvent {
  type: 'error';
  data: {
    code: string;
    message: string;
  };
}

export interface DoneEvent {
  type: 'done';
  data: {
    message_id: number;
    total_tokens: number;
    confidence: number;
    finish_reason: 'stop' | 'length' | 'error';
  };
}

// 요청 타입
export interface ChatMessageRequest {
  message: string;
  session_id?: number | null;
  context?: {
    page: 'main' | 'explore' | 'curated' | 'article_modal';
    article_id?: number | null;
  };
}

export interface ArticleChatRequest {
  message: string;
  session_id?: number | null;
}
```

### 10.4 시장 정보 타입

```typescript
// types/market.ts

export interface MarketIndex {
  symbol: string;
  name: string;
  price: number;
  change: number;
  change_percent: number;
  currency: string;
  updated_at: string;
}

export interface TrendingStock {
  symbol: string;
  name: string;
  market: string;
  price: number;
  change_percent: number;
  volume: number;
  related_article_count: number;
  trending_reason: string;
  logo_url: string | null;
}

export interface MarketOverview {
  indices: MarketIndex[];
  trending: TrendingStock[];
  market_status: 'open' | 'closed' | 'pre_market' | 'after_hours';
  next_update: string;
}
```

### 10.5 대시보드 타입

```typescript
// types/dashboard.ts

export interface Dashboard {
  category_preferences: Record<string, {
    count: number;
    percentage: number;
  }>;
  keyword_preferences: Record<string, number>;
  reading_history: Record<string, number>;
  liked_articles: LikedArticle[];
  chat_stats: ChatStats;
}

export interface LikedArticle {
  id: number;
  title: string;
  category: string;
  liked_at: string;
}

export interface ChatStats {
  total_sessions: number;
  total_messages: number;
  this_month_usage: number;
  monthly_limit: number;
}
```

### 10.6 인증 타입

```typescript
// types/auth.ts

export interface User {
  id: number;
  email: string;
  nickname: string;
  role: 'user' | 'admin';
  created_at: string;
}

export interface AuthTokens {
  access_token: string;
  refresh_token: string;
  token_type: 'Bearer';
  expires_in: number;
  refresh_expires_in: number;
}

export interface LoginResponse {
  access_token: string;
  refresh_token: string;
  token_type: 'Bearer';
  expires_in: number;
  refresh_expires_in: number;
  user: User;
}

export interface RegisterRequest {
  email: string;
  password: string;
  password_confirm: string;
  nickname: string;
}

export interface LoginRequest {
  email: string;
  password: string;
}
```

---

## 11. API 클라이언트 예제

### 11.1 Axios 인스턴스 설정

```typescript
// services/api/client.ts

import axios, { AxiosInstance, AxiosError } from 'axios';
import { useAuthStore } from '@/stores/auth';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1';

const apiClient: AxiosInstance = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json',
  },
});

// 요청 인터셉터: 토큰 추가
apiClient.interceptors.request.use(
  (config) => {
    const authStore = useAuthStore();
    if (authStore.accessToken) {
      config.headers.Authorization = `Bearer ${authStore.accessToken}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

// 응답 인터셉터: 토큰 갱신 처리
apiClient.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const authStore = useAuthStore();
    const originalRequest = error.config;

    if (error.response?.status === 401 && !originalRequest._retry) {
      originalRequest._retry = true;

      try {
        const newToken = await authStore.refreshAccessToken();
        originalRequest.headers.Authorization = `Bearer ${newToken}`;
        return apiClient(originalRequest);
      } catch (refreshError) {
        authStore.logout();
        window.location.href = '/login';
        return Promise.reject(refreshError);
      }
    }

    return Promise.reject(error);
  }
);

export default apiClient;
```

### 11.2 SSE 클라이언트

```typescript
// services/api/chat.ts

import { ChatMessageRequest, ChatSSEEvent } from '@/types/chat';
import { useAuthStore } from '@/stores/auth';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1';

export function streamChatMessage(
  request: ChatMessageRequest,
  onEvent: (event: ChatSSEEvent) => void,
  onError: (error: Error) => void
): AbortController {
  const authStore = useAuthStore();
  const controller = new AbortController();

  fetch(`${API_BASE_URL}/chat/messages`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Accept': 'text/event-stream',
      'Authorization': `Bearer ${authStore.accessToken}`,
    },
    body: JSON.stringify(request),
    signal: controller.signal,
  })
    .then(async (response) => {
      if (!response.ok) {
        const error = await response.json();
        throw new Error(error.error?.message || 'Unknown error');
      }

      const reader = response.body?.getReader();
      const decoder = new TextDecoder();

      if (!reader) {
        throw new Error('Response body is not readable');
      }

      let buffer = '';

      while (true) {
        const { done, value } = await reader.read();

        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n');
        buffer = lines.pop() || '';

        for (const line of lines) {
          if (line.startsWith('event: ')) {
            const eventType = line.slice(7);
            continue;
          }

          if (line.startsWith('data: ')) {
            try {
              const data = JSON.parse(line.slice(6));
              onEvent(data);
            } catch (e) {
              // JSON 파싱 실패 시 무시
            }
          }
        }
      }
    })
    .catch((error) => {
      if (error.name !== 'AbortError') {
        onError(error);
      }
    });

  return controller;
}
```

---

## 12. 문서 버전 이력

| 버전 | 날짜 | 변경 내용 |
|------|------|----------|
| v1.0.0 | 2026-02-06 | 초기 문서 작성 |
| v1.1.0 | 2026-02-06 | 시장 정보 API 추가, 대시보드 API 추가 |
| v2.0.0 | 2026-02-06 | API 버저닝(/api/v1), HATEOAS 링크, Cursor 페이지네이션, SSE 스트리밍, 표준화된 에러 코드 체계, Rate Limiting 명세 추가 |
