import { QUERY_STALE_TIMES } from "@/shared/api/queryClient";
import { queryOptions, useQuery } from "@tanstack/vue-query";
import { fetchDashboard, fetchDashboardStats } from "./dashboardApi";

export const dashboardQueryKeys = {
  adminDashboard: () => ["dashboard", "admin"] as const,
  adminStats: () => ["dashboard", "stats"] as const,
};

export function adminDashboardQueryOptions() {
  return queryOptions({
    queryKey: dashboardQueryKeys.adminDashboard(),
    queryFn: fetchDashboard,
    staleTime: QUERY_STALE_TIMES.adminStats,
  });
}

export function adminStatsQueryOptions() {
  return queryOptions({
    queryKey: dashboardQueryKeys.adminStats(),
    queryFn: fetchDashboardStats,
    staleTime: QUERY_STALE_TIMES.adminStats,
  });
}

export function useAdminDashboardQuery() {
  return useQuery(adminDashboardQueryOptions());
}

export function useAdminStatsQuery() {
  return useQuery(adminStatsQueryOptions());
}
