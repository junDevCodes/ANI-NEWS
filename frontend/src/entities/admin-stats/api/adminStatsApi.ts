// ============================================================
// 관리자 통계 API 호출
// ============================================================

import { apiClient } from "@/shared/api/client";
import type {
  AdminContentStats,
  AdminOverview,
  AdminSystemStatus,
  AdminUserStats,
  AdminDashboardData,
} from "../model/types";

/** 플랫폼 개요 (오늘 vs 어제 + 변동률) */
export async function fetchAdminOverview(): Promise<AdminOverview> {
  const response = await apiClient.get("/admin/stats/overview");
  return (response.data?.data ?? response.data) as AdminOverview;
}

/** 사용자 활동 통계 */
export async function fetchAdminUserStats(
  period: string = "7d",
): Promise<AdminUserStats> {
  const response = await apiClient.get("/admin/stats/users", {
    params: { period },
  });
  return (response.data?.data ?? response.data) as AdminUserStats;
}

/** 콘텐츠 통계 (카테고리 분포 + 인기 기사) */
export async function fetchAdminContentStats(
  period: string = "7d",
): Promise<AdminContentStats> {
  const response = await apiClient.get("/admin/stats/content", {
    params: { period },
  });
  return (response.data?.data ?? response.data) as AdminContentStats;
}

/** 시스템 상태 (DB/ES + 카운트) */
export async function fetchAdminSystemStatus(): Promise<AdminSystemStatus> {
  const response = await apiClient.get("/admin/stats/system");
  return (response.data?.data ?? response.data) as AdminSystemStatus;
}


// TODO: 백엔드 API 구현되면 사용하기
/** 뉴스 데이터 대시보드 (Spark 분석 결과) */
export async function fetchDailyAdminDashboard(): Promise<AdminDashboardData> {
  const today = new Date().toISOString().split("T")[0];
  const response = await apiClient.get(`/dashboard/admin/daily?date=${today}`);
  return (response.data?.data ?? response.data) as AdminDashboardData;
}
