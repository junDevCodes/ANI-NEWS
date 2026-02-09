# ANI News Frontend - 프로젝트 구조

## 기술 스택

| 기술 | 버전 | 용도 |
|------|------|------|
| Vue | 3.5+ | 프론트엔드 프레임워크 |
| TypeScript | 5.6+ | 정적 타입 시스템 |
| Vite | 6.0+ | 빌드 도구 |
| Pinia | 2.3+ | 상태 관리 |
| Vue Router | 4.5+ | 라우팅 |
| Tailwind CSS | 3.4+ | CSS 프레임워크 |
| Axios | 1.7+ | HTTP 클라이언트 |
| Vitest | 2.1+ | 테스트 프레임워크 |

---

## 디렉토리 구조

```
frontend/
├── public/                     # 정적 파일
│   └── favicon.svg            # 파비콘
├── src/
│   ├── __tests__/             # 테스트 파일
│   │   ├── components/        # 컴포넌트 테스트
│   │   ├── composables/       # Composable 테스트
│   │   ├── stores/            # Store 테스트
│   │   └── setup.ts           # 테스트 설정
│   ├── assets/                # 에셋 (이미지, 폰트 등)
│   ├── components/            # Vue 컴포넌트
│   │   ├── layout/            # 레이아웃 컴포넌트
│   │   │   ├── TheHeader.vue  # 헤더
│   │   │   ├── TheSideNav.vue # 사이드 네비게이션
│   │   │   ├── TheFooter.vue  # 푸터
│   │   │   └── index.ts       # 내보내기
│   │   ├── sections/          # 섹션 컴포넌트
│   │   │   ├── HeroSection.vue # 히어로 섹션
│   │   │   └── index.ts       # 내보내기
│   │   └── ui/                # UI 컴포넌트
│   │       ├── IconButton.vue # 아이콘 버튼
│   │       ├── Avatar.vue     # 아바타
│   │       ├── SearchBox.vue  # 검색 입력창
│   │       ├── SuggestionTags.vue # 추천 태그
│   │       └── index.ts       # 내보내기
│   ├── composables/           # Composition API 훅
│   │   ├── useTheme.ts        # 테마 관리
│   │   ├── useSearch.ts       # 검색 로직
│   │   └── index.ts           # 내보내기
│   ├── router/                # Vue Router 설정
│   │   └── index.ts           # 라우트 정의
│   ├── services/              # API 서비스
│   │   └── api/
│   │       └── client.ts      # Axios 클라이언트
│   ├── stores/                # Pinia 스토어
│   │   ├── themeStore.ts      # 테마 상태
│   │   ├── authStore.ts       # 인증 상태
│   │   ├── searchStore.ts     # 검색 상태
│   │   └── index.ts           # 내보내기
│   ├── styles/                # 스타일 파일
│   │   └── main.css           # Tailwind + 커스텀 스타일
│   ├── types/                 # TypeScript 타입
│   │   └── index.ts           # 타입 정의
│   ├── views/                 # 페이지 뷰
│   │   └── MainPage.vue       # 메인 페이지
│   ├── App.vue                # 루트 컴포넌트
│   ├── main.ts                # 엔트리 포인트
│   └── vite-env.d.ts          # Vite 타입 정의
├── .env.development           # 개발 환경 변수
├── .env.production            # 프로덕션 환경 변수
├── .gitignore                 # Git 제외 파일
├── index.html                 # HTML 템플릿
├── package.json               # 의존성 관리
├── postcss.config.js          # PostCSS 설정
├── tailwind.config.js         # Tailwind 설정
├── tsconfig.json              # TypeScript 설정
├── tsconfig.node.json         # Node TypeScript 설정
└── vite.config.ts             # Vite 설정
```

---

## 컴포넌트 설계 원칙

### 1. 단일 책임 원칙
각 컴포넌트는 하나의 역할만 담당합니다.

### 2. Props/Emits 명명 규칙
- Props: `camelCase`
- Events: `kebab-case` (예: `@update:modelValue`, `@tag-click`)

### 3. 컴포넌트 분류

| 분류 | 위치 | 설명 |
|------|------|------|
| Layout | `components/layout/` | 페이지 구조 (Header, Footer, Nav) |
| Section | `components/sections/` | 페이지 섹션 (Hero, Features 등) |
| UI | `components/ui/` | 재사용 가능한 UI 요소 |
| View | `views/` | 라우트와 연결된 페이지 |

---

## 상태 관리 (Pinia)

### 스토어 목록

| 스토어 | 파일 | 역할 |
|--------|------|------|
| theme | `themeStore.ts` | 다크모드/라이트모드 관리 |
| auth | `authStore.ts` | 인증 상태, JWT 토큰 관리 |
| search | `searchStore.ts` | AI 검색 상태, SSE 스트리밍 |

### 사용 예시

```typescript
import { useThemeStore } from '@/stores'

const themeStore = useThemeStore()
themeStore.toggleTheme()
```

---

## Composables

재사용 가능한 로직을 캡슐화합니다.

| Composable | 역할 |
|------------|------|
| `useTheme` | 테마 토글, 시스템 테마 감지 |
| `useSearch` | 검색 입력, 실행, 키보드 이벤트 |

---

## 스타일 가이드

### Tailwind 커스텀 클래스

| 클래스 | 설명 |
|--------|------|
| `.mesh-bg` | 메쉬 그라디언트 배경 애니메이션 |
| `.glass-panel` | 글래스모피즘 패널 |
| `.glass-input` | 글래스모피즘 입력창 |
| `.glass-pill` | 글래스 필 버튼 |
| `.search-glow` | 검색창 글로우 효과 |

### 색상

| 변수 | 값 | 용도 |
|------|-----|------|
| `primary` | `#3b82f6` | 브랜드 색상 |
| `background-light` | `#f8fafc` | 라이트 모드 배경 |
| `background-dark` | `#0a0a0c` | 다크 모드 배경 |

---

## 개발 명령어

```bash
# 개발 서버 실행
npm run dev

# 타입 체크
npm run type-check

# 빌드
npm run build

# 프리뷰
npm run preview

# 테스트 실행
npm run test

# 테스트 UI
npm run test:ui

# 테스트 커버리지
npm run test:coverage
```

---

## 테스트 구조

### 테스트 파일 위치
- 컴포넌트: `src/__tests__/components/`
- 스토어: `src/__tests__/stores/`
- Composables: `src/__tests__/composables/`

### 테스트 명명 규칙
```typescript
describe('컴포넌트/함수명', () => {
  describe('기능 그룹', () => {
    it('구체적인 동작을 설명해야 한다', () => {
      // 테스트 코드
    })
  })
})
```

---

## API 연동

### 기본 설정
- Base URL: `VITE_API_BASE_URL` 환경 변수
- 인증: JWT Bearer 토큰 (자동 갱신)

### 인터셉터
1. **요청 인터셉터**: Authorization 헤더 자동 추가
2. **응답 인터셉터**: 401 에러 시 토큰 자동 갱신

---

## 버전 이력

| 버전 | 날짜 | 변경 내용 |
|------|------|----------|
| v1.0.0 | 2026-02-06 | 초기 프로젝트 구조 설정 |
