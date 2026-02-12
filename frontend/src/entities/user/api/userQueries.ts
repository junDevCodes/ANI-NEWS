import { QUERY_STALE_TIMES } from "@/shared/api/queryClient";
import { queryOptions, useQuery } from "@tanstack/vue-query";
import { fetchUserProfile } from "./userApi";

export const userQueryKeys = {
  profile: () => ["user", "profile"] as const,
};

export function userProfileQueryOptions() {
  return queryOptions({
    queryKey: userQueryKeys.profile(),
    queryFn: fetchUserProfile,
    staleTime: QUERY_STALE_TIMES.profile,
  });
}

export function useUserProfileQuery() {
  return useQuery(userProfileQueryOptions());
}
