import { logError, logWarn } from "@/shared/lib/logger";
import { getApiErrorMessage } from "@/shared/lib/normalization";
import type { ChatMessage, ChatSession } from "@/entities/chat";
import type { SuggestionTag } from "@/entities/search";
import { defineStore } from "pinia";
import { computed, ref } from "vue";

interface StreamEventData {
  token?: string;
  session_id?: number;
  sessionId?: number;
  error?: string;
  message?: string;
}

const STREAM_REQUEST_TIMEOUT_MS = 30_000;
const MAX_STREAMING_LENGTH = 20_000;

function isAbortError(error: unknown): boolean {
  return error instanceof Error && error.name === "AbortError";
}

export const useSearchStore = defineStore("search", () => {
  const query = ref("");
  const isLoading = ref(false);
  const isStreaming = ref(false);
  const error = ref<string | null>(null);
  const currentSessionId = ref<number | null>(null);
  const messages = ref<ChatMessage[]>([]);
  const sessions = ref<ChatSession[]>([]);
  const streamingResponse = ref("");

  let streamController: AbortController | null = null;
  let activeRequestId = 0;

  const isQueryEmpty = computed(() => query.value.trim().length === 0);
  const hasConversation = computed(() => messages.value.length > 0);
  const lastMessage = computed(() =>
    messages.value.length ? messages.value[messages.value.length - 1] : null,
  );

  function setQuery(newQuery: string): void {
    query.value = newQuery;
  }

  function clearQuery(): void {
    query.value = "";
  }

  async function search(searchQuery: string): Promise<void> {
    const normalized = searchQuery.trim();
    if (!normalized || isLoading.value || isStreaming.value) {
      return;
    }

    isLoading.value = true;
    error.value = null;
    streamingResponse.value = "";
    activeRequestId += 1;
    const requestId = activeRequestId;

    messages.value.push({
      id: generateMessageId(),
      role: "user",
      content: normalized,
      timestamp: new Date().toISOString(),
    });

    try {
      await startStreaming(normalized, requestId);
    } catch (err) {
      if (requestId !== activeRequestId) {
        return;
      }

      error.value = getApiErrorMessage(err);
      isStreaming.value = false;
      closeSSEConnection();
      logError("AI 검색 요청이 실패했습니다.", { reason: error.value });
    } finally {
      if (requestId === activeRequestId) {
        isLoading.value = false;
      }
    }
  }

  async function startStreaming(
    searchQuery: string,
    requestId: number,
  ): Promise<void> {
    closeSSEConnection();
    streamController = new AbortController();

    const accessToken = localStorage.getItem("ani-access-token");
    if (!accessToken) {
      throw new Error("로그인이 필요합니다.");
    }

    let timeoutId: ReturnType<typeof setTimeout> | undefined;

    const resetTimeout = () => {
      if (timeoutId) clearTimeout(timeoutId);
      timeoutId = setTimeout(() => {
        streamController?.abort();
        // We throw a specific timeout error which will be caught in the catch block
        // However, aborting the controller will cause an AbortError in the fetch/read
        // We need to differentiate between user abort and timeout abort if possible,
        // or just handle the abort error and check a flag.
        // The original code had `timeoutTriggered` flag.
        timeoutTriggered = true;
      }, STREAM_REQUEST_TIMEOUT_MS);
    };

    let timeoutTriggered = false;
    resetTimeout();

    try {
      const baseURL =
        import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";
      const response = await fetch(`${baseURL}/chat/messages`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Accept: "text/event-stream",
          Authorization: `Bearer ${accessToken}`,
        },
        body: JSON.stringify({
          message: searchQuery,
          stream: true,
          session_id: currentSessionId.value,
        }),
        signal: streamController.signal,
      });

      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const reader = response.body?.getReader();
      if (!reader) {
        throw new Error("스트림 응답을 읽을 수 없습니다.");
      }

      isLoading.value = false;
      isStreaming.value = true;

      const decoder = new TextDecoder();
      let buffer = "";
      let eventName = "message";
      let isCompleted = false;

      while (true) {
        const { done, value } = await reader.read();
        
        // Reset timeout on data reception
        resetTimeout();

        if (done) {
          break;
        }

        if (requestId !== activeRequestId) {
          await reader.cancel();
          return;
        }

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n");
        buffer = lines.pop() ?? "";

        for (const rawLine of lines) {
          const line = rawLine.trim();
          if (!line) {
            continue;
          }

          if (line.startsWith("event:")) {
            eventName = line.slice(6).trim();
            continue;
          }

          if (line.startsWith("data:")) {
            const payload = line.slice(5).trim();
            const doneEvent = handleStreamEvent(eventName, payload, requestId);
            if (doneEvent) {
              isCompleted = true;
              break;
            }
          }
        }

        if (isCompleted) {
          await reader.cancel();
          break;
        }
      }

      // Flush remaining buffer
      buffer += decoder.decode();
      if (buffer.trim() && !isCompleted) {
          const lines = buffer.split("\n");
          for (const rawLine of lines) {
             const line = rawLine.trim();
             if (!line) continue;
             if (line.startsWith("event:")) {
                 eventName = line.slice(6).trim();
                 continue;
             }
             if (line.startsWith("data:")) {
                 const payload = line.slice(5).trim();
                 const doneEvent = handleStreamEvent(eventName, payload, requestId);
                 if (doneEvent) {
                     isCompleted = true;
                     break;
                 }
             }
          }
      }

      if (!isCompleted) {
        finalizeAssistantMessage(requestId);
      }
    } catch (err) {
      if (timeoutTriggered) {
        throw new Error("네트워크 지연으로 응답 시간이 초과되었습니다.");
      }
      if (isAbortError(err)) {
        throw new Error("요청이 취소되었습니다.");
      }
      throw err;
    } finally {
      clearTimeout(timeoutId);
    }
  }

  function handleStreamEvent(
    eventName: string,
    payload: string,
    requestId: number,
  ): boolean {
    if (requestId !== activeRequestId) {
      return true;
    }

    let data: StreamEventData = {};
    try {
      data = JSON.parse(payload) as StreamEventData;
    } catch {
      data = { token: payload };
    }

    if (eventName === "error") {
      const eventMessage =
        data.message ?? data.error ?? "AI 응답 처리 중 오류가 발생했습니다.";
      throw new Error(eventMessage);
    }

    if (typeof data.token === "string") {
      const remainingLength =
        MAX_STREAMING_LENGTH - streamingResponse.value.length;
      if (remainingLength > 0) {
        streamingResponse.value += data.token.slice(0, remainingLength);
      } else {
        logWarn("스트리밍 응답이 최대 길이를 초과하여 잘렸습니다.", {
          maxLength: MAX_STREAMING_LENGTH,
          requestId,
        });
      }
    }

    const sessionId =
      typeof data.sessionId === "number" ? data.sessionId : data.session_id;
    if (typeof sessionId === "number" && Number.isFinite(sessionId)) {
      currentSessionId.value = sessionId;
    }

    if (eventName === "done") {
      finalizeAssistantMessage(requestId);
      return true;
    }

    return false;
  }

  function finalizeAssistantMessage(requestId: number): void {
    if (requestId !== activeRequestId) {
      return;
    }

    if (streamingResponse.value.trim().length > 0) {
      messages.value.push({
        id: generateMessageId(),
        role: "assistant",
        content: streamingResponse.value,
        timestamp: new Date().toISOString(),
      });
    }

    streamingResponse.value = "";
    isStreaming.value = false;
    closeSSEConnection();
  }

  function closeSSEConnection(): void {
    if (streamController) {
      streamController.abort();
      streamController = null;
    }
  }

  function startNewSession(): void {
    if (isStreaming.value) {
      logWarn("스트리밍 중 세션 초기화 요청으로 연결을 종료합니다.");
    }

    closeSSEConnection();
    activeRequestId += 1;
    currentSessionId.value = null;
    messages.value = [];
    streamingResponse.value = "";
    error.value = null;
    isLoading.value = false;
    isStreaming.value = false;
    clearQuery();
  }

  async function loadSession(sessionId: number): Promise<void> {
    if (!Number.isInteger(sessionId) || sessionId <= 0) {
      error.value = "유효하지 않은 세션 ID입니다.";
      return;
    }

    currentSessionId.value = sessionId;
    messages.value = [];
    error.value = null;
  }

  function generateMessageId(): string {
    return `msg-${Date.now()}-${Math.random().toString(36).slice(2, 9)}`;
  }

  return {
    query,
    isLoading,
    isStreaming,
    error,
    currentSessionId,
    messages,
    sessions,
    streamingResponse,
    isQueryEmpty,
    hasConversation,
    lastMessage,
    setQuery,
    clearQuery,
    search,
    startNewSession,
    loadSession,
    closeSSEConnection,
  };
});

export const SUGGESTION_TAGS: SuggestionTag[] = [
  {
    id: "trending-news",
    label: "오늘의 주요 뉴스",
    icon: "trending_up",
    iconColor: "text-blue-500",
  },
  {
    id: "kospi-trend",
    label: "코스피 실시간 동향",
    icon: "show_chart",
    iconColor: "text-indigo-500",
  },
  {
    id: "politics",
    label: "주요 정치 이슈",
    icon: "account_balance",
    iconColor: "text-cyan-500",
  },
  {
    id: "weekly-economy",
    label: "주간 경제 브리핑",
    icon: "insights",
    iconColor: "text-violet-500",
  },
];
