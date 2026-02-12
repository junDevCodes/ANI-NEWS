import { queryOptions, useQuery } from "@tanstack/vue-query";
import { fetchAnalyticsOverview } from "./analyticsApi";

export const analyticsQueryKeys = {
  overview: () => ["analytics", "overview"] as const,
};

export function analyticsOverviewQueryOptions() {
  return queryOptions({
    queryKey: analyticsQueryKeys.overview(),
    queryFn: fetchAnalyticsOverview,
  });
}

export function useAnalyticsOverviewQuery() {
  return useQuery(analyticsOverviewQueryOptions());
}
