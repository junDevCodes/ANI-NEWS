import { QueryClient } from "@tanstack/vue-query";

export const QUERY_STALE_TIMES = {
  default: 2 * 60 * 1000,
  newsList: 30 * 1000,
  newsDetail: 10 * 60 * 1000,
  recommendations: 3 * 60 * 1000,
  profile: 20 * 60 * 1000,
  adminStats: 30 * 60 * 1000,
} as const;

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      refetchOnWindowFocus: false,
      staleTime: QUERY_STALE_TIMES.default,
    },
  },
});
