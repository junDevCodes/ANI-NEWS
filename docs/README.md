# SSAFY Custom News - 프로젝트 문서

## 문서 목록

| 순번 | 문서명 | 버전 | 설명 | 대상 |
|------|--------|------|------|------|
| 01 | [프로젝트 기획서](./01_PROJECT_OVERVIEW.md) | v2.0.0 | 프로젝트 개요, 아키텍처, 기술 스택, 보안, NFR | 전체 팀원 |
| 02 | [기능명세서](./02_FUNCTIONAL_SPECIFICATION.md) | v2.0.0 | 기능별 상세 요구사항, 비즈니스 규칙, Rate Limiting | 개발자 |
| 03 | [데이터베이스 ERD](./03_DATABASE_ERD.md) | v2.0.0 | DB 스키마, 테이블 정의, 정규화, Soft Delete, 파티셔닝 | Backend, Data |
| 04 | [API & DTO 명세서](./04_API_DTO_SPECIFICATION.md) | v2.0.0 | REST API 엔드포인트, HATEOAS, SSE, TypeScript 타입 | Frontend, Backend |
| 05 | [우선순위 구현 계획](./05_IMPLEMENTATION_PRIORITY.md) | v2.0.0 | 개발 일정, 태스크 목록, 버퍼, Rollback Plan | 전체 팀원 |
| 06 | [예외 처리 가이드](./06_ERROR_HANDLING.md) | v1.0.0 | 에러 핸들링, Fallback 전략, 에러 코드 체계 | Backend, Frontend |

---

## 프로젝트 정보

| 항목 | 내용 |
|------|------|
| 프로젝트명 | SSAFY Custom News - 개인 맞춤형 뉴스 큐레이팅 서비스 |
| 개발 기간 | 2026.02.06 ~ 2026.04.03 (8주) |
| 팀 인원 | 6명 |
| 기술 스택 | Vue 3 + Django 5 + PostgreSQL 16 + Elasticsearch + Kafka |

---

## 아키텍처 요약

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                              시스템 아키텍처 개요                                 │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│   Frontend (Vue 3)              Backend (Django 5)           Data Pipeline      │
│   ┌─────────────────┐          ┌─────────────────┐          ┌─────────────────┐│
│   │ • Vue 3.5+      │  HTTPS   │ • DRF + JWT     │          │ • Kafka         ││
│   │ • TypeScript    │◄────────►│ • pgvector      │◄────────►│ • Flink         ││
│   │ • Pinia         │  SSE     │ • OpenAI API    │          │ • Elasticsearch ││
│   │ • Tailwind CSS  │          │ • Circuit Breaker│          │ • Airflow       ││
│   └─────────────────┘          └─────────────────┘          └─────────────────┘│
│                                        │                                        │
│                                        ▼                                        │
│                               ┌─────────────────┐                               │
│                               │ PostgreSQL 16   │                               │
│                               │ + pgvector 0.8  │                               │
│                               │ + Partitioning  │                               │
│                               └─────────────────┘                               │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

---

## 주요 기술 결정 사항

### API 설계
- **버전 관리**: URL Path 방식 (`/api/v1/`)
- **페이지네이션**: Cursor 기반 (기본), Offset 기반 (검색)
- **인증**: JWT (Access: 15분, Refresh: 7일)
- **실시간 통신**: SSE (Server-Sent Events)

### 데이터베이스
- **정규화**: 3NF (Third Normal Form)
- **Soft Delete**: `deleted_at` 타임스탬프 사용
- **파티셔닝**: `stockprice` 테이블 월별 파티셔닝
- **벡터 검색**: pgvector HNSW 인덱스

### 장애 대응
- **Circuit Breaker**: 외부 서비스 장애 시 자동 차단
- **Fallback**: AI 서비스 장애 시 대체 응답
- **Rate Limiting**: 사용자별/엔드포인트별 요청 제한

---

## 문서 버전 이력

| 버전 | 날짜 | 변경 내용 |
|------|------|----------|
| v1.0.0 | 2026-02-06 | 초기 문서 작성 |
| v1.1.0 | 2026-02-06 | 프론트엔드 UI 기반 문서 보완 (정규화 DB, AI 세션, 시장 정보) |
| v2.0.0 | 2026-02-06 | 전면 개정 - 보안 아키텍처, NFR, Fault Tolerance, API 버저닝, HATEOAS, SSE, Cursor 페이지네이션, Soft Delete, 파티셔닝, Audit 로그, 에러 핸들링 가이드 추가 |

---

## 문서 작성 가이드

### 문서 업데이트 규칙
1. 주요 변경 시 문서 버전 업데이트 (SemVer)
2. 변경 이력 기록 필수
3. 관련 문서 간 일관성 유지
4. 코드 변경 시 관련 문서 동시 업데이트

### 버전 규칙 (SemVer)
- **Major (x.0.0)**: 구조적 변경, 호환성 없는 변경
- **Minor (0.x.0)**: 기능 추가, 하위 호환 가능
- **Patch (0.0.x)**: 버그 수정, 오타 수정

### 문서 작성 언어
- 모든 문서는 **한국어**로 작성
- 기술 용어는 영문 병기 가능 (예: 페이지네이션 (Pagination))
- 코드 예제의 주석도 한국어로 작성

---

## 빠른 참조

### 개발 환경 설정
```bash
# Backend
cd backend
python -m venv venv
. venv/Scripts/activate  # Windows
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver 8000

# Frontend
cd frontend
npm install
npm run dev
```

### 주요 엔드포인트
| 기능 | 엔드포인트 | 설명 |
|------|-----------|------|
| 뉴스 목록 | `GET /api/v1/articles` | Cursor 페이지네이션 |
| 뉴스 검색 | `GET /api/v1/articles/search` | ES 전문 검색 |
| AI 챗봇 | `POST /api/v1/chat/messages` | SSE 스트리밍 |
| 로그인 | `POST /api/v1/auth/login` | JWT 토큰 발급 |

### 에러 코드 분류
| 접두어 | 범위 | 설명 |
|--------|------|------|
| AUTH_* | 인증/인가 | 로그인, 토큰, 권한 |
| ARTICLE_* | 기사 | 조회, 좋아요 |
| CHAT_* | 채팅 | 세션, Rate Limit |
| VALIDATION_* | 유효성 | 입력값 검증 |
| SYSTEM_* | 시스템 | 서버, DB 오류 |

---

## 연관 문서

- [Backend Quick Start](../backend/QUICK_START.md)
- [Frontend Project Structure](../frontend/PROJECT_STRUCTURE.md)
- [Git Convention](./GIT_CONVENTION.md)
- [Code Convention](./CODE_CONVENTION.md)
- [Branch Strategy](./BRANCH_STRATEGY.md)
