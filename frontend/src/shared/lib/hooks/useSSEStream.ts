/**
 * SSE 스트리밍 Composable
 * fetch + ReadableStream 기반 범용 SSE 파서
 */
import { logError, logWarn } from "@/shared/lib/logger";
import { ref } from "vue";

// ============================================
// 타입 정의
// ============================================

/** SSE 콜백 인터페이스 */
export interface SSECallbacks {
  /** 이벤트 수신 시 호출 (true 반환 시 스트림 종료) */
  onEvent: (eventName: string, data: string) => boolean;
  /** 에러 발생 시 호출 */
  onError?: (error: Error) => void;
  /** 스트림 시작 시 호출 */
  onStreamStart?: () => void;
  /** 스트림 종료 시 호출 */
  onStreamEnd?: () => void;
}

const DEFAULT_TIMEOUT_MS = 30_000;

// ============================================
// Composable 정의
// ============================================

/**
 * SSE 스트리밍 훅
 * @returns SSE 관련 상태 및 메서드
 */
export function useSSEStream() {
  /** 스트리밍 활성 여부 */
  const isActive = ref(false);

  let controller: AbortController | null = null;

  // ============================================
  // Methods
  // ============================================

  /**
   * SSE 스트리밍 시작
   * @param url - 요청 URL
   * @param body - POST body 객체 또는 FormData (멀티모달 전송 시)
   * @param callbacks - 이벤트 콜백
   * @param timeoutMs - 타임아웃 (기본 30초)
   */
  async function start(
    url: string,
    body: Record<string, unknown> | FormData,
    callbacks: SSECallbacks,
    timeoutMs: number = DEFAULT_TIMEOUT_MS,
  ): Promise<void> {
    abort();
    controller = new AbortController();
    isActive.value = true;

    const accessToken = localStorage.getItem("ani-access-token");
    if (!accessToken) {
      const err = new Error("로그인이 필요합니다.");
      callbacks.onError?.(err);
      isActive.value = false;
      return;
    }

    let timeoutTriggered = false;
    const timeoutId = setTimeout(() => {
      timeoutTriggered = true;
      controller?.abort();
    }, timeoutMs);

    try {
      const baseURL = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";
      const fullUrl = url.startsWith("http")
        ? url
        : `${baseURL.replace(/\/$/, "")}/${url.replace(/^\//, "")}`;

      // FormData일 때는 Content-Type 미설정 (브라우저가 boundary 자동 추가)
      const isFormData = body instanceof FormData;
      const headers: Record<string, string> = {
        Accept: "application/json, text/event-stream, */*",
        Authorization: `Bearer ${accessToken}`,
      };
      if (!isFormData) {
        headers["Content-Type"] = "application/json";
      }

      const response = await fetch(fullUrl, {
        method: "POST",
        headers,
        body: isFormData ? body : JSON.stringify(body),
        signal: controller.signal,
      });

      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }
      
      if (!response.body) {
         throw new Error("스트림 응답을 읽을 수 없습니다.");
      }

      const reader = response.body.getReader();

      callbacks.onStreamStart?.();

      const decoder = new TextDecoder();
      let buffer = "";
      let eventName = "message";
      let isCompleted = false;

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n");
        buffer = lines.pop() ?? "";

        for (const rawLine of lines) {
          const line = rawLine.trim();
          if (!line) continue;

          if (line.startsWith("event:")) {
            eventName = line.slice(6).trim();
            continue;
          }

          if (line.startsWith("data:")) {
            const payload = line.slice(5).trim();
            const shouldStop = callbacks.onEvent(eventName, payload);
            if (shouldStop) {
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

      callbacks.onStreamEnd?.();
    } catch (err) {
      if (timeoutTriggered) {
        const timeoutError = new Error(
          "네트워크 지연으로 응답 시간이 초과되었습니다.",
        );
        callbacks.onError?.(timeoutError);
      } else if (err instanceof Error && err.name === "AbortError") {
        logWarn("SSE 스트리밍이 수동으로 중단되었습니다.");
      } else {
        const error =
          err instanceof Error
            ? err
            : new Error("알 수 없는 오류가 발생했습니다.");
        callbacks.onError?.(error);
        logError("SSE 스트리밍 오류", { message: error.message });
      }
    } finally {
      clearTimeout(timeoutId);
      isActive.value = false;
      controller = null;
    }
  }

  /**
   * 스트리밍 중단
   */
  function abort(): void {
    if (controller) {
      controller.abort();
      controller = null;
    }
    isActive.value = false;
  }

  return {
    isActive,
    start,
    abort,
  };
}
