# SSAFY Custom News - 우선순위 구현 계획

## 문서 정보

| 항목 | 내용 |
|------|------|
| **문서 버전** | v2.0.0 |
| **최종 수정일** | 2026-02-06 |
| **프로젝트 시작일** | 2026-02-06 |
| **프로젝트 종료일** | 2026-04-03 |
| **총 개발 기간** | 8주 (56일) |
| **버퍼 포함 기간** | 실제 개발 7주 + 버퍼 1주 |

---

## 1. 개발 페이즈 개요

### 1.1 타임라인 다이어그램

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                           프로젝트 타임라인 (버퍼 포함)                           │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│  Phase 1          Phase 2          Phase 3          Phase 4        Buffer       │
│  [기반 구축]      [핵심 기능]      [고급 기능]      [완성/QA]      [예비]        │
│                                                                                  │
│  Week 1-2         Week 3-4         Week 5-6         Week 7         Week 8       │
│  ━━━━━━━━━━       ━━━━━━━━━━       ━━━━━━━━━━       ━━━━━━━        ━━━━━━       │
│  (12일)           (12일)           (12일)           (6일)          (6일)        │
│                                                                                  │
│  • 환경설정       • 뉴스 CRUD      • AI 챗봇        • 통합 테스트   • 지연 대응   │
│  • DB 스키마      • 인증 시스템    • 대시보드       • 버그 수정     • 최적화      │
│  • 파이프라인     • 검색 기능      • 추천 고도화    • 성능 최적화   • 문서화      │
│  • Mock API       • 기본 UI        • 시장 정보      • 배포 준비                  │
│                                                                                  │
│  버퍼: 1일        버퍼: 1일        버퍼: 1일        버퍼: 0.5일    전체 버퍼     │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

### 1.2 병렬 개발 전략

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                         FE/BE 병렬 개발 전략 (Mock API)                          │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│  Week 1-2: 인프라 + Mock 정의                                                    │
│  ┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐              │
│  │   Backend       │    │   Frontend      │    │   Data Eng.     │              │
│  │   ───────────   │    │   ───────────   │    │   ───────────   │              │
│  │   DB 스키마     │    │   Mock API 작성 │    │   Kafka 설정    │              │
│  │   Django 모델   │    │   컴포넌트 구조 │    │   Flink 개발    │              │
│  │   API 스펙 확정 │←──→│   Pinia 스토어  │    │   ES 인덱스     │              │
│  └─────────────────┘    └─────────────────┘    └─────────────────┘              │
│                                                                                  │
│  Week 3-4: 실제 API 연동                                                         │
│  ┌─────────────────┐    ┌─────────────────┐                                     │
│  │   Backend       │    │   Frontend      │                                     │
│  │   ───────────   │    │   ───────────   │                                     │
│  │   인증 API      │───→│   Mock → Real   │                                     │
│  │   뉴스 API      │───→│   API 교체      │                                     │
│  │   검색 API      │───→│   에러 핸들링   │                                     │
│  └─────────────────┘    └─────────────────┘                                     │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. 우선순위 정의

### 2.1 우선순위 레벨

| Level | 정의 | 기준 | 지연 시 영향 |
|-------|------|------|-------------|
| **P0 (Critical)** | MVP 필수 기능 | 서비스 런칭에 반드시 필요 | 프로젝트 실패 |
| **P1 (High)** | 핵심 사용자 경험 | 주요 기능, 가능한 빨리 구현 | 사용자 경험 저하 |
| **P2 (Medium)** | 부가 기능 | 있으면 좋은 기능, 시간 여유 시 | 제품 가치 감소 |
| **P3 (Low)** | 개선 사항 | 후속 릴리즈 검토 | 영향 미미 |

### 2.2 기능별 우선순위 매트릭스

```
                         Impact (사업 가치)
                    High                 Low
              ┌─────────────────────────────────┐
        High  │  P0: 인증 시스템     P2: 리포트 │
              │  P0: 뉴스 CRUD                  │
   Effort     │  P0: 데이터 파이프라인          │
   (개발      ├─────────────────────────────────┤
    공수)     │  P0: AI 챗봇        P3: 테마    │
        Low   │  P1: 검색           P2: 알림    │
              │  P1: 대시보드                   │
              └─────────────────────────────────┘
```

### 2.3 의존성 그래프

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                              Critical Path Analysis                              │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│  [P1-03] PostgreSQL + pgvector ────┬───────────────────────────────────────┐    │
│          (1일)                      │                                       │    │
│                                     ▼                                       │    │
│  [P1-04] Django 모델 ──────────────┬───────────────────────────────────┐   │    │
│          (1일)                      │                                   │   │    │
│                                     ▼                                   ▼   ▼    │
│  [P2-04] 뉴스 목록 API ────────────┬──────────┐                              │
│          (1일)                      │          │                              │    │
│                                     ▼          ▼                              │    │
│  [P2-06] 좋아요 API ────────────────┬──────────────────────────────────┐     │    │
│          (1일)                      │                                   │     │    │
│                                     ▼                                   │     │    │
│  [P3-04] 추천 알고리즘 ─────────────┬──────────────────────────────┐   │     │    │
│          (1.5일)                    │                               │   │     │    │
│                                     ▼                               │   │     │    │
│  [P3-06] 큐레이팅 API ──────────────┴──────────────────────────────┐│   │     │    │
│          (1일)                                                      ││   │     │    │
│                                                                     ▼▼   ▼     ▼    │
│  [P4-01] 통합 테스트 ◄─────────────────────────────────────────────────────────    │
│          (2일)                                                                  │
│                                                                                  │
│  ★ Critical Path 총 소요: 8.5일 (버퍼 미포함)                                   │
│  ★ 이 경로상 지연 = 전체 프로젝트 지연                                          │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Phase 1: 기반 구축 (Week 1-2)

### 3.1 목표
- 개발 환경 구축 및 표준화
- 데이터베이스 스키마 설계 및 적용
- 데이터 파이프라인 기본 설정
- **Mock API 정의 (FE/BE 병렬 개발 지원)**

### 3.2 태스크 목록

| ID | 태스크 | 우선순위 | 담당 | 예상 공수 | 버퍼 | 의존성 | 산출물 |
|----|--------|----------|------|----------|------|--------|--------|
| P1-01 | Backend 프로젝트 초기화 | P0 | BE | 0.5일 | 0.1일 | - | Django 프로젝트 |
| P1-02 | Frontend 프로젝트 초기화 | P0 | FE | 0.5일 | 0.1일 | - | Vue 프로젝트 |
| P1-03 | PostgreSQL + pgvector 설정 | P0 | DE | 1일 | 0.2일 | P1-01 | DB 인스턴스 |
| P1-04 | Django 모델 정의 및 마이그레이션 | P0 | BE | 1일 | 0.2일 | P1-03 | 모델 코드 |
| P1-05 | Elasticsearch 설정 및 인덱스 생성 | P0 | DE | 1일 | 0.2일 | - | ES 인덱스 |
| P1-06 | Kafka + Zookeeper 설정 | P0 | DE | 1일 | 0.2일 | - | Kafka 클러스터 |
| P1-07 | RSS Producer 개발 | P0 | DE | 2일 | 0.3일 | P1-06 | Producer 코드 |
| P1-08 | Flink Consumer 개발 | P0 | DE | 2일 | 0.3일 | P1-06, P1-03, P1-05 | Consumer 코드 |
| P1-09 | Docker Compose 환경 구성 | P1 | DE | 1일 | 0.2일 | P1-03 ~ P1-06 | docker-compose.yml |
| P1-10 | Git 브랜치 전략 및 CI 설정 | P1 | 팀장 | 0.5일 | 0.1일 | - | CI/CD 파이프라인 |
| **P1-11** | **Mock API 정의 및 MSW 설정** | **P0** | **FE** | **1일** | **0.2일** | **P1-02** | **Mock 서버** |
| **P1-12** | **API 스펙 문서화 (OpenAPI)** | **P1** | **BE** | **0.5일** | **0.1일** | **P1-04** | **Swagger 문서** |

### 3.3 Week 1-2 Gantt Chart

```
                Week 1                        Week 2
                Mon Tue Wed Thu Fri    Mon Tue Wed Thu Fri
P1-01 BE 초기화  ██
P1-02 FE 초기화  ██
P1-03 PostgreSQL     ████
P1-04 Django 모델        ████
P1-05 Elasticsearch  ████
P1-06 Kafka              ████
P1-07 RSS Producer           ████████
P1-08 Flink Consumer             ████████████
P1-09 Docker                             ████
P1-10 CI/CD      ██
P1-11 Mock API       ████
P1-12 API 스펙           ██
                                              ░░ (버퍼 1일)
```

### 3.4 Mock API 전략

```typescript
// frontend/src/mocks/handlers.ts
import { http, HttpResponse } from 'msw';

export const handlers = [
  // 뉴스 목록 Mock
  http.get('/api/v1/articles', ({ request }) => {
    return HttpResponse.json({
      success: true,
      data: mockArticles,
      pagination: {
        type: 'cursor',
        next_cursor: 'eyJpZCI6MjB9',
        has_next: true,
        total_count: 100
      }
    });
  }),

  // 로그인 Mock
  http.post('/api/v1/auth/login', async ({ request }) => {
    const body = await request.json();
    if (body.email === 'test@example.com') {
      return HttpResponse.json({
        success: true,
        data: {
          access_token: 'mock_access_token',
          refresh_token: 'mock_refresh_token',
          user: mockUser
        }
      });
    }
    return HttpResponse.json({
      success: false,
      error: { code: 'AUTH_INVALID_CREDENTIALS', message: '이메일 또는 비밀번호가 올바르지 않습니다.' }
    }, { status: 401 });
  }),

  // AI 챗봇 Mock (SSE)
  http.post('/api/v1/chat/messages', () => {
    const stream = new ReadableStream({
      start(controller) {
        const events = [
          'event: session_created\ndata: {"session_id": 1, "title": "테스트 세션"}\n\n',
          'event: token\ndata: {"content": "안녕하세요! "}\n\n',
          'event: token\ndata: {"content": "무엇을 도와드릴까요?"}\n\n',
          'event: done\ndata: {"message_id": 1, "confidence": 0.95}\n\n'
        ];
        events.forEach((event, i) => {
          setTimeout(() => controller.enqueue(new TextEncoder().encode(event)), i * 100);
        });
        setTimeout(() => controller.close(), events.length * 100);
      }
    });
    return new HttpResponse(stream, {
      headers: { 'Content-Type': 'text/event-stream' }
    });
  })
];
```

### 3.5 Definition of Done (DoD)

- [ ] Backend/Frontend 프로젝트 구조 완성
- [ ] `mynews_article`, `mynews_userarticleinteraction` 테이블 생성
- [ ] pgvector 확장 활성화 및 HNSW 인덱스 생성
- [ ] Elasticsearch `news` 인덱스 생성 (nori analyzer)
- [ ] Kafka → Flink → PostgreSQL/ES 파이프라인 동작 확인
- [ ] Docker Compose로 전체 인프라 1-command 실행
- [ ] main/dev 브랜치 보호 규칙 설정
- [ ] **Mock API로 Frontend 기본 화면 렌더링 확인**
- [ ] **OpenAPI 스펙 문서 배포 (Swagger UI)**

### 3.6 Rollback Plan

| 리스크 | 감지 방법 | 롤백 절차 |
|--------|----------|----------|
| pgvector 설치 실패 | 마이그레이션 에러 | 일반 PostgreSQL로 대체, 추천 기능 후순위 |
| Kafka 클러스터 불안정 | Consumer lag 증가 | Redis Pub/Sub으로 대체 |
| Flink Job 실패 | 모니터링 알림 | Python Consumer로 대체 |

---

## 4. Phase 2: 핵심 기능 (Week 3-4)

### 4.1 목표
- 인증 시스템 완성 (JWT + 계정 잠금)
- 뉴스 CRUD API 구현 (탐색 페이지 + 모달)
- 뉴스 검색 기능 구현 (Elasticsearch)
- **Mock API → Real API 교체**

### 4.2 태스크 목록

| ID | 태스크 | 우선순위 | 담당 | 예상 공수 | 버퍼 | 의존성 | 산출물 |
|----|--------|----------|------|----------|------|--------|--------|
| P2-01 | 회원가입 API | P0 | BE | 1일 | 0.2일 | P1-04 | API 엔드포인트 |
| P2-02 | 로그인/로그아웃 API | P0 | BE | 1일 | 0.2일 | P2-01 | JWT 토큰 발급 |
| P2-03 | JWT 토큰 관리 + 계정 잠금 | P0 | BE | 0.5일 | 0.1일 | P2-02 | 미들웨어 |
| P2-04 | 뉴스 목록 API (Cursor 페이지네이션) | P0 | BE | 1일 | 0.2일 | P1-04 | API 엔드포인트 |
| P2-05 | 뉴스 상세 API (조회수 증가) | P0 | BE | 0.5일 | 0.1일 | P2-04 | API 엔드포인트 |
| P2-06 | 좋아요 추가/취소 API | P0 | BE | 1일 | 0.2일 | P2-04 | API 엔드포인트 |
| P2-07 | 뉴스 검색 API (ES + 하이라이팅) | P1 | BE | 1.5일 | 0.3일 | P1-05, P2-04 | API 엔드포인트 |
| P2-08 | 회원가입/로그인 UI | P0 | FE | 2일 | 0.3일 | P2-01, P2-02 | Vue 컴포넌트 |
| P2-09 | 탐색 페이지 뉴스 피드 UI | P0 | FE | 2.5일 | 0.4일 | P2-04 | Vue 컴포넌트 |
| P2-10 | 뉴스 상세 모달 UI | P0 | FE | 1.5일 | 0.2일 | P2-05 | Vue 컴포넌트 |
| P2-11 | 뉴스 검색 UI | P1 | FE | 1.5일 | 0.2일 | P2-07 | Vue 컴포넌트 |
| P2-12 | Pinia 스토어 설정 | P1 | FE | 1일 | 0.2일 | P2-08 | Store 코드 |
| P2-13 | 사이드바 네비게이션 UI | P0 | FE | 1일 | 0.2일 | P2-09 | Vue 컴포넌트 |
| **P2-14** | **Mock → Real API 교체** | **P0** | **FE** | **1일** | **0.2일** | **P2-01~P2-07** | **API 연동** |
| **P2-15** | **API 통합 테스트 작성** | **P1** | **BE** | **1일** | **0.2일** | **P2-01~P2-07** | **테스트 코드** |

### 4.3 Week 3-4 Gantt Chart

```
                Week 3                        Week 4
                Mon Tue Wed Thu Fri    Mon Tue Wed Thu Fri
P2-01 회원가입 API   ████
P2-02 로그인 API         ████
P2-03 JWT/계정잠금           ██
P2-04 뉴스 목록 API      ████
P2-05 뉴스 상세 API          ██
P2-06 좋아요 API                 ████
P2-07 검색 API                       ██████
P2-08 로그인 UI      ████████
P2-09 뉴스 목록 UI           ██████████
P2-10 뉴스 상세 UI                   ██████
P2-11 검색 UI                            ██████
P2-12 Pinia 설정     ████
P2-13 사이드바 UI                ████
P2-14 API 교체                           ████
P2-15 통합 테스트                            ████
                                              ░░ (버퍼 1일)
```

### 4.4 API 교체 전략

```typescript
// frontend/src/services/api/index.ts

// 환경 변수로 Mock/Real 전환
const USE_MOCK = import.meta.env.VITE_USE_MOCK === 'true';

// Mock 서버 초기화 (개발 환경에서만)
if (USE_MOCK && import.meta.env.DEV) {
  const { worker } = await import('@/mocks/browser');
  await worker.start({ onUnhandledRequest: 'bypass' });
}

// API 클라이언트는 동일하게 사용
// Mock 사용 시: MSW가 요청 인터셉트
// Real 사용 시: 실제 백엔드로 요청
```

### 4.5 Definition of Done (DoD)

- [ ] 회원가입/로그인/로그아웃 E2E 동작
- [ ] JWT 기반 인증 플로우 완성 (Access: 15분, Refresh: 7일)
- [ ] 계정 잠금 로직 동작 (5회 실패 → 5분 잠금)
- [ ] 뉴스 목록 조회 API 동작 (Cursor 페이지네이션)
- [ ] 뉴스 상세 조회 API 동작 (조회수 자동 증가)
- [ ] 좋아요 추가/취소 기능 동작 (멱등성 보장)
- [ ] Elasticsearch 검색 동작 (한글 형태소 분석, 하이라이팅)
- [ ] 탐색 페이지 뉴스 피드 UI 완성 (무한 스크롤)
- [ ] 뉴스 상세 모달 UI 완성 (좋아요, 공유 버튼)
- [ ] **Mock API에서 Real API로 완전 전환**
- [ ] **API 통합 테스트 커버리지 > 60%**

### 4.6 Rollback Plan

| 리스크 | 감지 방법 | 롤백 절차 |
|--------|----------|----------|
| API 교체 시 버그 | E2E 테스트 실패 | Mock 모드로 복귀, 점진적 교체 |
| ES 검색 성능 저하 | 응답 시간 > 500ms | PostgreSQL LIKE 검색으로 대체 |
| JWT 토큰 문제 | 인증 실패 다수 발생 | 세션 기반 인증으로 임시 전환 |

---

## 5. Phase 3: 고급 기능 (Week 5-6)

### 5.1 목표
- AI 챗봇 기능 구현 (SSE 스트리밍)
- 개인화 추천 알고리즘 구현 (pgvector)
- 대시보드 시각화
- 시장 정보 연동

### 5.2 태스크 목록

| ID | 태스크 | 우선순위 | 담당 | 예상 공수 | 버퍼 | 의존성 | 산출물 |
|----|--------|----------|------|----------|------|--------|--------|
| P3-01 | 전역 챗봇 API (SSE 스트리밍) | P0 | BE | 2일 | 0.3일 | P2-07 | API 엔드포인트 |
| P3-02 | 기사 기반 챗봇 API | P0 | BE | 1.5일 | 0.2일 | P2-05 | API 엔드포인트 |
| P3-03 | 대화 세션 관리 API | P1 | BE | 1.5일 | 0.2일 | P3-01 | API 엔드포인트 |
| P3-04 | 코사인 유사도 추천 구현 | P0 | BE | 1.5일 | 0.2일 | P1-04 | 추천 로직 |
| P3-05 | 키워드/카테고리 추천 구현 | P1 | BE | 1일 | 0.2일 | P3-04 | 추천 로직 |
| P3-06 | 큐레이팅 API | P0 | BE | 1일 | 0.2일 | P3-04, P3-05 | API 엔드포인트 |
| P3-07 | 대시보드 API | P1 | BE | 1.5일 | 0.2일 | P2-06 | API 엔드포인트 |
| P3-08 | 메인 페이지 AI 검색 UI | P0 | FE | 2일 | 0.3일 | P3-01 | Vue 컴포넌트 |
| P3-09 | 대화 히스토리 UI | P1 | FE | 1.5일 | 0.2일 | P3-03 | Vue 컴포넌트 |
| P3-10 | 뉴스 모달 내 챗봇 UI | P0 | FE | 1.5일 | 0.2일 | P3-02 | Vue 컴포넌트 |
| P3-11 | 대시보드 페이지 UI | P1 | FE | 2일 | 0.3일 | P3-07 | Vue 컴포넌트 |
| P3-12 | 차트 라이브러리 연동 (Chart.js) | P1 | FE | 1일 | 0.2일 | P3-11 | 차트 컴포넌트 |
| P3-13 | 시장 정보 API | P2 | BE | 1.5일 | 0.2일 | P1-04 | API 엔드포인트 |
| P3-14 | 시장 전망/트렌드 기업 UI | P2 | FE | 1.5일 | 0.2일 | P3-13 | Vue 컴포넌트 |
| **P3-15** | **OpenAI Fallback 구현** | **P0** | **BE** | **0.5일** | **0.1일** | **P3-01** | **Fallback 로직** |
| **P3-16** | **Rate Limiting 구현** | **P1** | **BE** | **0.5일** | **0.1일** | **P3-01** | **미들웨어** |

### 5.3 Week 5-6 Gantt Chart

```
                Week 5                        Week 6
                Mon Tue Wed Thu Fri    Mon Tue Wed Thu Fri
P3-01 전역 챗봇 API  ████████
P3-02 기사 챗봇 API          ██████
P3-03 세션 관리 API              ██████
P3-04 코사인 추천    ██████
P3-05 키워드 추천            ████
P3-06 큐레이팅 API               ████
P3-07 대시보드 API                   ██████
P3-08 AI 검색 UI     ████████
P3-09 히스토리 UI            ██████
P3-10 모달 챗봇 UI               ██████
P3-11 대시보드 UI                    ████████
P3-12 차트 연동                              ████
P3-13 시장 정보 API                  ██████
P3-14 시장 정보 UI                       ██████
P3-15 Fallback                   ██
P3-16 Rate Limit                     ██
                                              ░░ (버퍼 1일)
```

### 5.4 AI 서비스 Fallback 전략

```python
# backend/chat/services/ai_service.py

class AIService:
    """AI 서비스 with Circuit Breaker & Fallback"""

    def __init__(self):
        self.circuit_breaker = CircuitBreaker(
            failure_threshold=5,
            recovery_timeout=60,
            expected_exception=OpenAIError
        )
        self.fallback_responses = {
            'default': '죄송합니다. 현재 AI 서비스가 일시적으로 불안정합니다. 잠시 후 다시 시도해주세요.',
            'article_summary': '기사 요약 서비스가 일시적으로 불가합니다. 직접 기사를 읽어주세요.',
            'recommendation': '추천 서비스가 일시적으로 불가합니다. 최신 뉴스를 표시합니다.'
        }

    @circuit_breaker
    async def generate_response(self, messages: list, context_type: str = 'default') -> AsyncGenerator[str, None]:
        try:
            # Primary: OpenAI API
            response = await openai.chat.completions.create(
                model="gpt-4o-mini",
                messages=messages,
                stream=True,
                max_tokens=1000,
                temperature=0.7
            )
            async for chunk in response:
                if chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content

        except OpenAIError as e:
            # Circuit Breaker 트리거
            logger.error(f"OpenAI API 오류: {e}")
            raise

    async def generate_with_fallback(self, messages: list, context_type: str = 'default') -> AsyncGenerator[str, None]:
        try:
            async for token in self.generate_response(messages, context_type):
                yield token
        except CircuitBreakerOpen:
            # Fallback 응답
            yield self.fallback_responses.get(context_type, self.fallback_responses['default'])
```

### 5.5 Definition of Done (DoD)

- [ ] 메인 페이지 AI 검색 동작 (SSE 스트리밍)
- [ ] 뉴스 모달 내 기사 기반 챗봇 동작
- [ ] 대화 세션 저장 및 히스토리 조회 동작
- [ ] 4가지 추천 알고리즘 구현 (cosine, keyword, category, hybrid)
- [ ] 큐레이팅 페이지 동작 (추천 사유 표시)
- [ ] 대시보드 4가지 시각화 완성
- [ ] **AI 서비스 Fallback 동작 확인**
- [ ] **Rate Limiting 동작 확인 (10/분, 100/일, 1000/월)**
- [ ] (선택) 시장 전망/트렌드 기업 사이드바 동작

### 5.6 Rollback Plan

| 리스크 | 감지 방법 | 롤백 절차 |
|--------|----------|----------|
| OpenAI API 장애 | Circuit Breaker Open | Fallback 메시지 표시, 캐시된 응답 사용 |
| OpenAI 비용 초과 | 비용 알림 | Rate Limit 강화, GPT-3.5로 다운그레이드 |
| SSE 연결 불안정 | 클라이언트 에러 로그 | Polling 방식으로 전환 |
| 추천 품질 저하 | 사용자 피드백 | random 알고리즘으로 전환 |

---

## 6. Phase 4: 완성 및 QA (Week 7)

### 6.1 목표
- 통합 테스트 및 E2E 테스트
- 버그 수정 및 성능 최적화
- 문서화 및 배포 준비

### 6.2 태스크 목록

| ID | 태스크 | 우선순위 | 담당 | 예상 공수 | 버퍼 | 의존성 | 산출물 |
|----|--------|----------|------|----------|------|--------|--------|
| P4-01 | API 단위 테스트 | P0 | BE | 1.5일 | 0.2일 | Phase 3 | 테스트 코드 |
| P4-02 | Frontend 단위 테스트 | P1 | FE | 1.5일 | 0.2일 | Phase 3 | 테스트 코드 |
| P4-03 | E2E 테스트 (Playwright) | P1 | FE | 1.5일 | 0.2일 | P4-01, P4-02 | E2E 시나리오 |
| P4-04 | 성능 테스트 (k6) | P1 | DE | 1일 | 0.2일 | P4-01 | 성능 리포트 |
| P4-05 | 버그 수정 | P0 | 전체 | 2일 | 0.3일 | P4-01 ~ P4-04 | 버그 픽스 |
| P4-06 | API 응답 최적화 | P1 | BE | 0.5일 | 0.1일 | P4-04 | 최적화 코드 |
| P4-07 | Frontend 최적화 (Lazy Loading) | P1 | FE | 0.5일 | 0.1일 | P4-04 | 최적화 코드 |
| P4-08 | 문서화 업데이트 | P1 | 전체 | 0.5일 | 0.1일 | - | 최신 문서 |
| P4-09 | 배포 스크립트 작성 | P1 | DE | 0.5일 | 0.1일 | - | 배포 스크립트 |
| P4-10 | 최종 QA | P0 | 전체 | 1일 | 0.2일 | P4-05 | QA 체크리스트 |

### 6.3 Week 7 Gantt Chart

```
                Week 7
                Mon Tue Wed Thu Fri Sat
P4-01 API 테스트     ██████
P4-02 FE 테스트      ██████
P4-03 E2E 테스트         ██████
P4-04 성능 테스트            ████
P4-05 버그 수정          ████████████
P4-06 BE 최적화                  ██
P4-07 FE 최적화                  ██
P4-08 문서화                         ██
P4-09 배포 스크립트                  ██
P4-10 최종 QA                        ████
                                      ░░ (버퍼 0.5일)
```

### 6.4 성능 테스트 기준

```yaml
# k6 성능 테스트 설정
scenarios:
  # 일반 부하 테스트
  normal_load:
    executor: 'ramping-vus'
    startVUs: 0
    stages:
      - duration: '2m', target: 50    # 2분간 50명까지 증가
      - duration: '5m', target: 50    # 5분간 50명 유지
      - duration: '2m', target: 0     # 2분간 0명까지 감소

  # 스파이크 테스트
  spike_test:
    executor: 'ramping-vus'
    startVUs: 0
    stages:
      - duration: '10s', target: 100  # 급격한 부하 증가
      - duration: '1m', target: 100   # 유지
      - duration: '10s', target: 0    # 급격한 감소

# 성능 기준 (SLO)
thresholds:
  http_req_duration:
    - 'p(50) < 100'   # 50%ile < 100ms
    - 'p(95) < 200'   # 95%ile < 200ms
    - 'p(99) < 500'   # 99%ile < 500ms
  http_req_failed:
    - 'rate < 0.01'   # 에러율 < 1%
  http_reqs:
    - 'rate > 100'    # 초당 100 요청 이상

# 엔드포인트별 기준
endpoints:
  - name: 'GET /api/v1/articles'
    p95_limit: 150ms
    p99_limit: 300ms

  - name: 'GET /api/v1/articles/search'
    p95_limit: 300ms
    p99_limit: 500ms

  - name: 'POST /api/v1/chat/messages'
    p95_limit: 2000ms  # AI 응답 시작까지
    p99_limit: 5000ms
```

### 6.5 Definition of Done (DoD)

- [ ] API 테스트 커버리지 80% 이상
- [ ] Frontend 테스트 커버리지 70% 이상
- [ ] 주요 시나리오 E2E 테스트 통과
- [ ] 성능 테스트 통과 (P95 < 200ms, 에러율 < 1%)
- [ ] Critical 버그 0건, Major 버그 < 3건
- [ ] API 문서 최신화 (OpenAPI 3.0)
- [ ] README 업데이트 (설치, 실행 방법)
- [ ] 배포 준비 완료 (Docker 이미지 빌드)

### 6.6 배포 Rollback Plan

```yaml
# 배포 롤백 전략
deployment:
  strategy: blue-green

  # 배포 절차
  steps:
    1. 새 버전 배포 (Green)
    2. 헬스체크 통과 확인 (30초)
    3. 10% 트래픽 전환 (Canary)
    4. 5분간 모니터링 (에러율, 응답시간)
    5. 50% 트래픽 전환
    6. 5분간 모니터링
    7. 100% 트래픽 전환
    8. 이전 버전 (Blue) 대기 (30분)

  # 롤백 조건
  rollback_triggers:
    - error_rate > 5%
    - p95_latency > 500ms
    - health_check_failed > 3회 연속

  # 롤백 절차
  rollback_steps:
    1. 트래픽을 Blue로 즉시 전환
    2. Green 인스턴스 격리
    3. 로그 수집 및 원인 분석
    4. 핫픽스 후 재배포
```

---

## 7. Buffer Week (Week 8)

### 7.1 목적
- 이전 Phase 지연 대응
- 추가 최적화 및 폴리싱
- 기술 부채 해소

### 7.2 버퍼 사용 우선순위

| 우선순위 | 항목 | 예상 공수 |
|----------|------|----------|
| 1 | P0 태스크 지연 해소 | 필요한 만큼 |
| 2 | P1 태스크 지연 해소 | 필요한 만큼 |
| 3 | 성능 최적화 (캐싱, 쿼리) | 2일 |
| 4 | 코드 리팩토링 | 1일 |
| 5 | 문서화 보완 | 1일 |
| 6 | P2 기능 구현 | 남은 시간 |

### 7.3 버퍼 미사용 시 활용

버퍼를 사용하지 않을 경우 다음 항목 진행:

```
┌─────────────────────────────────────────────────────────────────┐
│  버퍼 미사용 시 추가 작업                                        │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  1. P2 기능 구현                                                 │
│     ├─ 일일 리포트 (Airflow + Spark)                            │
│     ├─ 기사-종목 감성 분석                                       │
│     └─ 알림 시스템                                               │
│                                                                  │
│  2. 인프라 개선                                                  │
│     ├─ Redis 캐싱 계층 추가                                      │
│     ├─ CDN 설정 (이미지, 정적 파일)                              │
│     └─ 모니터링 대시보드 (Grafana)                               │
│                                                                  │
│  3. 사용자 경험 개선                                             │
│     ├─ 다크 모드                                                 │
│     ├─ PWA 지원                                                  │
│     └─ 접근성 개선 (a11y)                                        │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

---

## 8. 리스크 관리

### 8.1 리스크 매트릭스

| 리스크 | 확률 | 영향도 | 점수 | 완화 전략 | 대응 담당 |
|--------|------|--------|------|----------|----------|
| OpenAI API 비용 초과 | Medium | High | 6 | 토큰 제한, 응답 캐싱, Rate Limiting | BE |
| OpenAI API 장애 | Low | High | 4 | Circuit Breaker, Fallback 메시지 | BE |
| 크롤링 차단 | High | Medium | 6 | 다중 소스, User-Agent 관리, 백업 RSS | DE |
| pgvector 성능 이슈 | Medium | Medium | 4 | HNSW 인덱스, 배치 크기 조정, 캐싱 | BE |
| 개발 지연 | Medium | High | 6 | 버퍼 시간 확보, 범위 조정, 페어 프로그래밍 | 팀장 |
| ES 인덱싱 지연 | Low | Medium | 2 | 벌크 인덱싱, 비동기 처리 | DE |
| FE/BE 통합 이슈 | Medium | Medium | 4 | Mock API, 조기 통합 테스트 | FE/BE |

### 8.2 리스크 점수 계산

```
점수 = 확률 × 영향도

확률: Low(1), Medium(2), High(3)
영향도: Low(1), Medium(2), High(3)

점수 6 이상: 적극 대응 필요
점수 4-5: 모니터링 강화
점수 3 이하: 일반 모니터링
```

### 8.3 에스컬레이션 정책

| 상황 | 에스컬레이션 대상 | 응답 시간 |
|------|------------------|----------|
| Critical 버그 발견 | 팀장 → 담당자 | 1시간 |
| Phase 지연 예상 | 팀장 → 전체 팀 | 당일 |
| 외부 서비스 장애 | 담당자 → 팀장 | 30분 |
| 리스크 점수 6 이상 | 팀장 → PM | 당일 |

---

## 9. MVP (Minimum Viable Product)

### 9.1 MVP 범위 (P0)

| 기능 | 상태 | 설명 | 담당 |
|------|------|------|------|
| 회원가입/로그인 | 필수 | JWT 기반 인증, 계정 잠금 | BE |
| 메인 페이지 AI 검색 | 필수 | SSE 스트리밍, Fallback | BE/FE |
| 탐색 페이지 뉴스 피드 | 필수 | Cursor 페이지네이션, 무한 스크롤 | BE/FE |
| 뉴스 상세 모달 | 필수 | 본문, 이미지, 좋아요 | BE/FE |
| 좋아요 기능 | 필수 | 추가/취소, 멱등성 | BE |
| 기본 추천 (cosine) | 필수 | pgvector 기반 | BE |
| 데이터 파이프라인 | 필수 | Kafka → Flink → DB/ES | DE |

### 9.2 Post-MVP (P1+)

| 기능 | 우선순위 | 설명 | Phase |
|------|----------|------|-------|
| 뉴스 검색 | P1 | ES 전문 검색 + 하이라이팅 | 2 |
| 대화 세션 관리 | P1 | AI 대화 히스토리 저장 | 3 |
| 기사 기반 챗봇 | P1 | 모달 내 Q&A | 3 |
| 대시보드 | P1 | 사용자 통계 시각화 | 3 |
| 다양한 추천 알고리즘 | P1 | keyword, category, hybrid | 3 |
| 시장 전망/트렌드 기업 | P2 | 지수, 종목 정보 | 3 |
| 기사-종목 연결 | P2 | 감성 분석 | Buffer |
| 일일 리포트 | P2 | Spark 배치 분석 | Buffer |
| 소셜 로그인 | P3 | OAuth2 연동 | 후속 |

---

## 10. 데이터 마이그레이션 계획

### 10.1 마이그레이션 전략

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                         데이터 마이그레이션 전략                                  │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│  1. 스키마 마이그레이션 (Django Migrations)                                      │
│     ├─ 새 테이블 생성: CREATE TABLE (forward)                                   │
│     ├─ 테이블 삭제: DROP TABLE (backward)                                       │
│     └─ 컬럼 추가/삭제: ALTER TABLE (forward/backward)                           │
│                                                                                  │
│  2. 데이터 마이그레이션                                                          │
│     ├─ 배치 처리: 1000건 단위 INSERT                                            │
│     ├─ 트랜잭션: 배치별 COMMIT                                                  │
│     └─ 진행률 로깅: 10% 단위 로그                                               │
│                                                                                  │
│  3. 무중단 마이그레이션                                                          │
│     ├─ 신규 컬럼: NULL 허용 → 데이터 채움 → NOT NULL 변경                       │
│     ├─ 컬럼 삭제: 코드에서 미사용 → 배포 → 컬럼 삭제                            │
│     └─ 테이블 교체: 신규 테이블 → 동기화 → 이름 교체                            │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

### 10.2 마이그레이션 Rollback

```python
# backend/scripts/migration_rollback.py

class MigrationRollback:
    """마이그레이션 롤백 스크립트"""

    def __init__(self, migration_name: str):
        self.migration_name = migration_name
        self.backup_suffix = f"_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

    def create_backup(self, table_name: str):
        """테이블 백업 생성"""
        backup_table = f"{table_name}{self.backup_suffix}"
        with connection.cursor() as cursor:
            cursor.execute(f"CREATE TABLE {backup_table} AS SELECT * FROM {table_name}")
        logger.info(f"백업 생성: {backup_table}")
        return backup_table

    def rollback_migration(self):
        """마이그레이션 롤백 실행"""
        try:
            # Django migrate 롤백
            call_command('migrate', self.app_name, self.previous_migration, '--fake')

            # 백업에서 복원
            self.restore_from_backup()

            logger.info(f"롤백 완료: {self.migration_name}")

        except Exception as e:
            logger.error(f"롤백 실패: {e}")
            raise

    def verify_rollback(self) -> bool:
        """롤백 검증"""
        # 데이터 무결성 검사
        # 외래 키 제약 조건 확인
        # 레코드 수 비교
        pass
```

---

## 11. 주간 마일스톤

| 주차 | 목표 | 주요 산출물 | 검증 방법 |
|------|------|------------|----------|
| Week 1 | 환경 구축, Mock API | 프로젝트 구조, DB 스키마, Mock 서버 | Docker Compose 실행, Mock UI 렌더링 |
| Week 2 | 파이프라인 완성 | Kafka-Flink 파이프라인, ES 인덱스 | 데이터 흐름 E2E 확인 |
| Week 3 | 인증 + 뉴스 API | 인증 시스템, 뉴스 CRUD | API 테스트 통과 |
| Week 4 | 검색 + UI | ES 검색, 기본 UI, API 교체 | E2E 테스트 통과 |
| Week 5 | AI 챗봇 | 챗봇 API + UI, SSE 스트리밍 | 챗봇 대화 시나리오 통과 |
| Week 6 | 추천 + 대시보드 | 큐레이팅, 대시보드, 시장 정보 | 추천 품질 확인 |
| Week 7 | 테스트 + QA | 테스트 커버리지 80%, 버그 수정 | 성능 테스트 통과 |
| Week 8 | 버퍼/최적화 | 배포 준비, 문서화 | 최종 QA 체크리스트 |

---

## 12. 회의 및 커뮤니케이션

### 12.1 정기 회의

| 회의 | 빈도 | 시간 | 목적 | 참석자 |
|------|------|------|------|--------|
| Daily Standup | 매일 | 10:00 (15분) | 진행 상황, 블로커 공유 | 전체 |
| Weekly Planning | 매주 월요일 | 10:30 (30분) | 주간 목표 설정 | 전체 |
| Weekly Review | 매주 금요일 | 16:00 (1시간) | 주간 성과 리뷰, 데모 | 전체 |
| Tech Review | 필요시 | - | 기술 결정, 아키텍처 리뷰 | 관련자 |
| Retrospective | 격주 금요일 | 17:00 (30분) | 프로세스 개선 | 전체 |

### 12.2 커뮤니케이션 채널

| 채널 | 용도 | 응답 기대 시간 |
|------|------|---------------|
| GitLab/GitHub Issues | 태스크 관리, 버그 트래킹 | 24시간 |
| Mattermost/Slack | 일반 논의, 긴급 이슈 | 1시간 |
| GitLab/GitHub PR | 코드 리뷰 | 24시간 |
| 이메일 | 공식 커뮤니케이션 | 24시간 |
| 긴급 연락망 | Critical 이슈 | 30분 |

### 12.3 의사결정 기록

모든 주요 의사결정은 다음 형식으로 기록:

```markdown
## ADR-001: API 버저닝 전략

### 상태
승인됨 (2026-02-06)

### 컨텍스트
API 버전 관리 방식을 결정해야 함

### 결정
URL Path 방식 선택 (/api/v1/)

### 대안
1. URL Path: /api/v1/ (선택)
2. Header: X-API-Version
3. Query: ?version=1

### 근거
- 명시적이고 직관적
- 캐싱 용이
- 브라우저에서 직접 테스트 가능

### 결과
모든 API는 /api/v1/ 프리픽스 사용
```

---

## 13. 버전 계획

```
v0.1.0 (Alpha)     - Week 4 완료 시점
  • 기본 뉴스 CRUD
  • 인증 시스템
  • Mock → Real API 전환
  • 내부 테스트용

v0.5.0 (Beta)      - Week 6 완료 시점
  • AI 챗봇 (SSE 스트리밍)
  • 추천 시스템
  • 대시보드
  • 제한된 사용자 테스트

v0.9.0 (RC)        - Week 7 완료 시점
  • 통합 테스트 완료
  • 성능 최적화
  • 버그 수정
  • 최종 QA

v1.0.0 (Release)   - Week 8 완료 시점
  • 전체 기능 완성
  • 문서화 완료
  • 배포 준비 완료
  • 프로젝트 완료
```

---

## 14. 문서 버전 이력

| 버전 | 날짜 | 변경 내용 |
|------|------|----------|
| v1.0.0 | 2026-02-06 | 초기 문서 작성 |
| v1.1.0 | 2026-02-06 | 시장 정보 API 추가, Gantt Chart 보완 |
| v2.0.0 | 2026-02-06 | 버퍼 시간 추가 (10-15%/Phase), Mock API 병렬 개발 전략, 성능 테스트 기준 (P95 < 200ms), 데이터 마이그레이션 Rollback 계획, 리스크 매트릭스 점수화, 에스컬레이션 정책 추가 |
