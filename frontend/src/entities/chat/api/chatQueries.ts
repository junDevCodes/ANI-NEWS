import { queryOptions, useQuery } from "@tanstack/vue-query";
import { toValue, type MaybeRefOrGetter } from "vue";
import { fetchChatSessionDetail, fetchChatSessions } from "./chatApi";

export const chatQueryKeys = {
  sessions: () => ["chat", "sessions"] as const,
  sessionDetail: (sessionId: number) =>
    ["chat", "sessions", sessionId] as const,
};

export function chatSessionsQueryOptions() {
  return queryOptions({
    queryKey: chatQueryKeys.sessions(),
    queryFn: fetchChatSessions,
  });
}

export function chatSessionDetailQueryOptions(sessionId: number) {
  return queryOptions({
    queryKey: chatQueryKeys.sessionDetail(sessionId),
    queryFn: () => fetchChatSessionDetail(sessionId),
  });
}

export function useChatSessionsQuery() {
  return useQuery(chatSessionsQueryOptions());
}

export function useChatSessionDetailQuery(
  sessionId: MaybeRefOrGetter<number | null | undefined>,
) {
  return useQuery(() => {
    const resolvedSessionId = toValue(sessionId);
    return {
      ...chatSessionDetailQueryOptions(resolvedSessionId ?? 0),
      enabled:
        typeof resolvedSessionId === "number" &&
        Number.isInteger(resolvedSessionId) &&
        resolvedSessionId > 0,
    };
  });
}
