/**
 * ANI News 프론트엔드 타입 정의
 * 모든 인터페이스와 타입을 중앙 집중식으로 관리
 */

// ============================================
// 사용자 관련 타입
// ============================================

/** 사용자 정보 */
export interface User {
  id: number
  email: string
  username: string
  profileImageUrl?: string
  createdAt: string
}

/** 인증 상태 */
export interface AuthState {
  user: User | null
  accessToken: string | null
  refreshToken: string | null
  isAuthenticated: boolean
  isLoading: boolean
}

/** 로그인 요청 DTO */
export interface LoginRequest {
  email: string
  password: string
}

/** 회원가입 요청 DTO */
export interface RegisterRequest {
  email: string
  password: string
  password_confirm: string
}

/** 로그인 응답 DTO */
export interface LoginResponse {
  message: string
  data: {
    user: User
    accessToken: string
    refreshToken: string
  }
}

// ============================================
// 테마 관련 타입
// ============================================

/** 테마 모드 */
export type ThemeMode = 'light' | 'dark' | 'system'

/** 테마 상태 */
export interface ThemeState {
  mode: ThemeMode
  isDark: boolean
}

// ============================================
// 검색 관련 타입
// ============================================

/** 검색 상태 */
export interface SearchState {
  query: string
  isLoading: boolean
  isStreaming: boolean
  error: string | null
}

/** 추천 태그 */
export interface SuggestionTag {
  id: string
  label: string
  icon: string
  iconColor: string
}

/** AI 챗봇 메시지 */
export interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  timestamp: string
  references?: ChatReference[]
  referencedArticles?: ArticleSummary[]
}

/** AI 채팅 세션 */
export interface ChatSession {
  id: number
  title: string
  messageCount: number
  createdAt: string
  updatedAt: string
}

/** 채팅 참조 기사 (SSE reference 이벤트용) */
export interface ChatReference {
  title: string
  url: string
  category?: string
}

/** 채팅 세션 상세 (메시지 포함) */
export interface ChatSessionDetail extends ChatSession {
  isActive: boolean
  messages: ChatMessage[]
}

/** 채팅 메시지 요청 DTO */
export interface ChatMessageRequest {
  message: string
  session_id?: number | null
  context?: string
}

// ============================================
// 뉴스 기사 관련 타입
// ============================================

/** 뉴스 소스 (언론사) */
export interface NewsSource {
  id: number
  name: string
  logoUrl?: string
}

/** 기사 요약 정보 (목록용) */
export interface ArticleSummary {
  id: number
  title: string
  summary: string
  writer: string
  writeDate: string
  category: ArticleCategory
  imageUrl?: string
  source: NewsSource
  keywords: string[]
  viewCount: number
  likeCount: number
}

/** 기사 상세 정보 */
export interface ArticleDetail extends ArticleSummary {
  content: string
  url: string
  isLiked: boolean
  relatedStocks?: RelatedStock[]
}

/** 기사 카테고리 */
export type ArticleCategory =
  | '전체'
  | 'IT_과학'
  | '건강'
  | '경제'
  | '교육'
  | '국제'
  | '라이프스타일'
  | '문화'
  | '사건사고'
  | '사회일반'
  | '산업'
  | '스포츠'
  | '여성복지'
  | '여행레저'
  | '연예'
  | '정치'
  | '지역'
  | '취미'

/** 정렬 옵션 */
export type SortOption = 'latest' | 'recommend' | 'popular'

// ============================================
// 시장 정보 관련 타입
// ============================================

/** 관련 종목 */
export interface RelatedStock {
  symbol: string
  name: string
  price: number
  changePercent: number
  sentiment: 'positive' | 'negative' | 'neutral'
  sentimentScore?: number
}

/** 시장 지수 */
export interface MarketIndex {
  symbol: string
  name: string
  price: number
  changePercent: number
  currency: string
  marketStatus: 'open' | 'closed' | 'pre-market' | 'after-hours'
}

// ============================================
// API 응답 관련 타입
// ============================================

/** 기본 API 응답 */
export interface ApiResponse<T> {
  message: string
  data: T
  _links?: HateoasLinks
}

/** HATEOAS 링크 */
export interface HateoasLinks {
  self: string
  next?: string | null
  prev?: string | null
  [key: string]: string | null | undefined
}

/** 페이지네이션 정보 */
export interface PaginationInfo {
  totalCount: number
  totalPages: number
  currentPage: number
  limit: number
  hasNext: boolean
  nextCursor?: string
}

/** 페이지네이션된 응답 */
export interface PaginatedResponse<T> {
  message: string
  data: {
    items: T[]
    pagination: PaginationInfo
  }
  _links?: HateoasLinks
}

/** API 에러 응답 */
export interface ApiError {
  message: string
  code: string
  details?: Record<string, string[]>
}

// ============================================
// 네비게이션 관련 타입
// ============================================

/** 네비게이션 아이템 */
export interface NavItem {
  id: string
  icon: string
  label: string
  to?: string
  action?: () => void
}

/** 푸터 링크 */
export interface FooterLink {
  label: string
  href: string
  category?: ArticleCategory
}

// ============================================
// 컴포넌트 Props 타입
// ============================================

/** 아이콘 버튼 Props */
export interface IconButtonProps {
  icon: string
  label?: string
  size?: 'sm' | 'md' | 'lg'
  variant?: 'ghost' | 'solid' | 'outline'
  disabled?: boolean
}

/** 아바타 Props */
export interface AvatarProps {
  src?: string
  alt: string
  size?: 'sm' | 'md' | 'lg'
  fallback?: string
}

// ============================================
// 탐색 페이지 관련 타입
// ============================================

/** 탐색 페이지 카테고리 탭 */
export interface ExploreTab {
  id: string
  label: string
  hasDropdown?: boolean
}

/** 날씨 정보 */
export interface WeatherInfo {
  location: string
  temperature: number
  condition: string
  conditionIcon: string
  high: number
  low: number
}

/** 탐색 기사 (프론트엔드 표시용) */
export interface ExploreArticle {
  id: number
  title: string
  summary?: string
  imageUrl: string
  sourceLogoUrl?: string
  sourceCount: number
  publishedAt: string
  category?: ArticleCategory
}

// ============================================
// 유틸리티 타입
// ============================================

/** SSE 이벤트 데이터 */
export interface SSEMessageEvent {
  token?: string
  sessionId?: number
  totalTokens?: number
  error?: string
}

/** Toast 알림 타입 */
export type ToastType = 'success' | 'error' | 'warning' | 'info'

/** Toast 알림 */
export interface Toast {
  id: string
  type: ToastType
  message: string
  duration?: number
}
