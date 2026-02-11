import { apiClient } from "@/shared/api/client";
import type { AnalyticsOverview } from "../model/types";

export async function fetchAnalyticsOverview(): Promise<AnalyticsOverview> {
  const response = await apiClient.get("/analytics/overview");
  return (response.data?.data ?? response.data) as AnalyticsOverview;
}
