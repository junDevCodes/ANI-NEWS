// ============================================================
// 관리자 통계 API 타입 정의
// ============================================================

// ── Overview ──

export interface DayStats {
  dau: number;
  new_users: number;
  articles_collected: number;
  total_reads: number;
  total_likes: number;
  total_chat_sessions: number;
}

export interface ChangePercent {
  dau: number;
  new_users: number;
  articles_collected: number;
  total_reads: number;
  total_likes: number;
  total_chat_sessions: number;
}

export interface Cumulative {
  total_users: number;
  total_articles: number;
}

export interface AdminOverview {
  today: DayStats;
  yesterday: DayStats;
  change_percent: ChangePercent;
  cumulative: Cumulative;
}

// ── Users ──

export interface DailyUserStatsItem {
  date: string;
  /** 시간별 모드에서 "0시"~"23시" 라벨 */
  label?: string;
  dau: number;
  new_users: number;
  active_readers: number;
  active_likers: number;
  active_chatters: number;
}

export interface UserStatsSummary {
  avg_dau: number;
  total_new_users: number;
  peak_dau: number;
  peak_date: string | null;
}

export interface AdminUserStats {
  /** 데이터 단위: "daily" (일별) 또는 "hourly" (시간별) */
  granularity?: "daily" | "hourly";
  daily: DailyUserStatsItem[];
  summary: UserStatsSummary;
}

// ── Content ──

export interface DailyContentItem {
  date: string;
  /** 시간별 모드에서 "0시"~"23시" 라벨 */
  label?: string;
  articles_collected: number;
  articles_read: number;
  articles_liked: number;
}

export interface CategoryDistribution {
  category: string;
  count: number;
  ratio: number;
}

export interface TopArticle {
  id: number;
  title: string;
  category: string | null;
  view_count: number;
  like_count: number;
}

export interface AdminContentStats {
  /** 데이터 단위: "daily" (일별) 또는 "hourly" (시간별) */
  granularity?: "daily" | "hourly";
  daily: DailyContentItem[];
  category_distribution: CategoryDistribution[];
  top_articles: TopArticle[];
}

// ── System ──

export interface ServiceStatus {
  status: "up" | "down";
  latency_ms: number | null;
}

export interface SystemCounts {
  total_users: number;
  total_articles: number;
  total_categories: number;
  total_chat_sessions: number;
}

export interface AdminSystemStatus {
  database: ServiceStatus;
  elasticsearch: ServiceStatus;
  counts: SystemCounts;
}

// ── Dashboard Data (from features/news-stats) ──

export interface TopKeyword {
  keyword: string;
  count: number;
}

export type AdminDashboardPeriod = "daily" | "week" | "month" | "year";

export interface AdminDashboardData {
  report_date: string;
  period_type?: "daily" | "week" | "month" | "year";
  period_start?: string;
  period_end?: string;
  total_articles: number;
  analysis_engine: string;
  category_counts: Record<string, number>;
  top_keywords: TopKeyword[];
  trend_keywords: TopKeyword[];
  hourly_distribution: Record<string, number>;
  source_counts: Record<string, number>;
}
