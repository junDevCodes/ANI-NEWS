// ============================================================
// 관리자 통계 API 호출
// ============================================================

import { apiClient } from "@/shared/api/client";
import type {
  AdminContentStats,
  AdminDashboardPeriod,
  TopKeyword,
  AdminOverview,
  AdminSystemStatus,
  AdminUserStats,
  AdminDashboardData,
} from "../model/types";

interface DailyDashboardEnvelope {
  date: string;
  exists: boolean;
  report: unknown;
  updated_at: string | null;
}

interface PeriodicDashboardEnvelope {
  period: "week" | "month" | "year";
  period_start: string;
  period_end: string;
  exists: boolean;
  report: unknown;
  updated_at: string | null;
}

function getTodayDateString(): string {
  return new Date().toISOString().split("T")[0];
}

function normalizeKeywordList(value: unknown): TopKeyword[] {
  if (!Array.isArray(value)) {
    return [];
  }

  return value
    .map((item) => {
      if (!item || typeof item !== "object") {
        return null;
      }

      const row = item as Partial<TopKeyword>;
      if (!row.keyword || typeof row.keyword !== "string") {
        return null;
      }

      return {
        keyword: row.keyword,
        count: Math.max(0, Number(row.count) || 0),
      };
    })
    .filter((item): item is TopKeyword => item !== null);
}

function normalizeCountMap(value: unknown): Record<string, number> {
  if (!value || typeof value !== "object" || Array.isArray(value)) {
    return {};
  }

  return Object.entries(value as Record<string, unknown>).reduce(
    (acc, [key, rawValue]) => {
      const count = Number(rawValue);
      if (!Number.isNaN(count) && Number.isFinite(count) && count >= 0) {
        acc[key] = count;
      }
      return acc;
    },
    {} as Record<string, number>,
  );
}

function createFallbackDashboardData(
  period: AdminDashboardPeriod,
  baseDate: string,
): AdminDashboardData {
  return {
    report_date: baseDate,
    period_type: period === "daily" ? "daily" : period,
    period_start: period === "daily" ? undefined : baseDate,
    period_end: period === "daily" ? undefined : baseDate,
    total_articles: 0,
    analysis_engine: "spark",
    category_counts: {},
    top_keywords: [],
    trend_keywords: [],
    hourly_distribution: {},
    source_counts: {},
  };
}

function normalizeDashboardData(
  payload: unknown,
  fallbackData: AdminDashboardData,
): AdminDashboardData {
  if (!payload || typeof payload !== "object" || Array.isArray(payload)) {
    return fallbackData;
  }

  const data = payload as Partial<AdminDashboardData>;
  return {
    report_date:
      typeof data.report_date === "string" && data.report_date.length > 0
        ? data.report_date
        : fallbackData.report_date,
    period_type:
      data.period_type ??
      fallbackData.period_type,
    period_start:
      typeof data.period_start === "string" ? data.period_start : fallbackData.period_start,
    period_end:
      typeof data.period_end === "string" ? data.period_end : fallbackData.period_end,
    total_articles: Math.max(0, Number(data.total_articles) || 0),
    analysis_engine:
      typeof data.analysis_engine === "string" && data.analysis_engine.length > 0
        ? data.analysis_engine
        : fallbackData.analysis_engine,
    category_counts: normalizeCountMap(data.category_counts),
    top_keywords: normalizeKeywordList(data.top_keywords),
    trend_keywords: normalizeKeywordList(data.trend_keywords),
    hourly_distribution: normalizeCountMap(data.hourly_distribution),
    source_counts: normalizeCountMap(data.source_counts),
  };
}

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

/** 뉴스 데이터 대시보드 (일간/월간/연간) */
export async function fetchAdminDashboard(
  period: AdminDashboardPeriod = "daily",
  baseDate: string = getTodayDateString(),
): Promise<AdminDashboardData> {
  const fallbackData = createFallbackDashboardData(period, baseDate);

  if (period === "daily") {
    const response = await apiClient.get("/dashboard/admin/daily", {
      params: { date: baseDate },
    });
    const envelope = (response.data?.data ?? response.data) as DailyDashboardEnvelope;
    return envelope.exists
      ? normalizeDashboardData(envelope.report, fallbackData)
      : fallbackData;
  }

  const response = await apiClient.get("/dashboard/admin/periodic", {
    params: { period, date: baseDate },
  });
  const envelope = (response.data?.data ?? response.data) as PeriodicDashboardEnvelope;

  if (!envelope.exists) {
    return {
      ...fallbackData,
      period_start: envelope.period_start ?? fallbackData.period_start,
      period_end: envelope.period_end ?? fallbackData.period_end,
    };
  }

  const report = normalizeDashboardData(envelope.report, fallbackData);
  return {
    ...report,
    period_type: report.period_type ?? period,
    period_start: report.period_start ?? envelope.period_start,
    period_end: report.period_end ?? envelope.period_end,
  };
}
