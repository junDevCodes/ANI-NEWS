/**
 * 관리자 대시보드 타입 정의
 *
 * 백엔드 AdminDashboardSerializer 응답 구조와 1:1 대응합니다.
 */

export interface TopKeyword {
  keyword: string;
  count: number;
}

export interface AdminDashboardData {
  report_date: string;
  total_articles: number;
  analysis_engine: string;
  category_counts: Record<string, number>;
  top_keywords: TopKeyword[];
  trend_keywords: TopKeyword[];
  hourly_distribution: Record<string, number>;
  source_counts: Record<string, number>;
}
