/**
 * 대시보드 API 서비스 모듈
 *
 * 사용자 대시보드 및 통계 데이터 관련 API를 호출합니다.
 */

import { apiClient } from "@/shared/api/client";

// ============================================
// 응답 타입
// ============================================

/** 대시보드 데이터 */
export interface DashboardData {
  category_preferences: Record<string, number>;
  keyword_preferences: Record<string, number>;
  reading_history: Record<string, number>;
  liked_articles: Array<{
    id: number;
    title: string;
    write_date: string;
  }>;
  chat_stats: {
    total_sessions: number;
    total_messages: number;
  };
}

/** 대시보드 통계 */
export interface DashboardStats {
  total_read: number;
  total_liked: number;
  top_category: string | null;
  top_keyword: string | null;
  weekly_read_count: number;
}

// ============================================
// API 함수
// ============================================

/** 대시보드 데이터 조회 */
export async function fetchDashboard(): Promise<DashboardData> {
  const response = await apiClient.get("/dashboard/");
  return response.data?.data;
}

/** 대시보드 통계 조회 */
export async function fetchDashboardStats(): Promise<DashboardStats> {
  const response = await apiClient.get("/dashboard/stats");
  return response.data?.data;
}
