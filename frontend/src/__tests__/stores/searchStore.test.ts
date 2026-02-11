import {
  SUGGESTION_TAGS,
  useSearchStore,
} from "@/features/search/model/searchStore";
import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

function createAbortError(): Error {
  const error = new Error("요청이 취소되었습니다.");
  Object.defineProperty(error, "name", { value: "AbortError" });
  return error;
}

describe("SearchStore", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
    vi.mocked(localStorage.getItem).mockReturnValue(null);
    vi.stubGlobal("fetch", vi.fn());
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("초기 상태가 비어 있어야 한다", () => {
    const store = useSearchStore();
    expect(store.query).toBe("");
    expect(store.isLoading).toBe(false);
    expect(store.isStreaming).toBe(false);
    expect(store.messages).toHaveLength(0);
    expect(store.error).toBeNull();
  });

  it("쿼리 설정/초기화가 동작해야 한다", () => {
    const store = useSearchStore();
    store.setQuery("테스트");
    expect(store.query).toBe("테스트");
    store.clearQuery();
    expect(store.query).toBe("");
  });

  it("세션 초기화가 모든 상태를 리셋해야 한다", () => {
    const store = useSearchStore();
    store.setQuery("기존 쿼리");
    store.startNewSession();

    expect(store.currentSessionId).toBeNull();
    expect(store.messages).toHaveLength(0);
    expect(store.query).toBe("");
    expect(store.error).toBeNull();
    expect(store.isLoading).toBe(false);
    expect(store.isStreaming).toBe(false);
  });

  it("토큰 없이 검색하면 오류를 설정해야 한다", async () => {
    const store = useSearchStore();
    await store.search("삼성전자");

    expect(store.error).toBe("로그인이 필요합니다.");
    expect(store.isLoading).toBe(false);
    expect(store.isStreaming).toBe(false);
    expect(store.messages).toHaveLength(1);
    expect(store.messages[0].role).toBe("user");
  });

  it("유효하지 않은 세션 ID 로드 시 오류를 설정해야 한다", async () => {
    const store = useSearchStore();
    await store.loadSession(0);
    expect(store.error).toBe("유효하지 않은 세션 ID입니다.");
  });

  it("스트리밍 중 세션 초기화 시 경쟁 상태가 발생하지 않아야 한다", async () => {
    vi.mocked(localStorage.getItem).mockReturnValue("token");
    vi.stubGlobal(
      "fetch",
      vi.fn().mockImplementation((_url: string, options?: RequestInit) => {
        return new Promise((_resolve, reject) => {
          options?.signal?.addEventListener("abort", () => {
            reject(createAbortError());
          });
        });
      }),
    );

    const store = useSearchStore();
    const pending = store.search("동시성 테스트");
    await Promise.resolve();
    store.startNewSession();
    await pending;

    expect(store.error).toBeNull();
    expect(store.isLoading).toBe(false);
    expect(store.isStreaming).toBe(false);
    expect(store.messages).toHaveLength(0);
  });

  it("네트워크 지연이 길면 타임아웃 오류를 설정해야 한다", async () => {
    vi.useFakeTimers();
    vi.mocked(localStorage.getItem).mockReturnValue("token");
    vi.stubGlobal(
      "fetch",
      vi.fn().mockImplementation((_url: string, options?: RequestInit) => {
        return new Promise((_resolve, reject) => {
          options?.signal?.addEventListener("abort", () => {
            reject(createAbortError());
          });
        });
      }),
    );

    const store = useSearchStore();
    const pending = store.search("지연 테스트");
    await vi.advanceTimersByTimeAsync(30_001);
    await pending;

    expect(store.error).toBe("네트워크 지연으로 응답 시간이 초과되었습니다.");
    expect(store.isLoading).toBe(false);
    expect(store.isStreaming).toBe(false);
  });

  it("잘못된 SSE JSON 데이터도 토큰으로 처리해야 한다", async () => {
    vi.mocked(localStorage.getItem).mockReturnValue("token");

    const encoder = new TextEncoder();
    const stream = new ReadableStream<Uint8Array>({
      start(controller) {
        controller.enqueue(
          encoder.encode(
            'event: message\ndata: 일반 문자열 토큰\n\nevent: done\ndata: {"session_id": 1}\n\n',
          ),
        );
        controller.close();
      },
    });

    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        body: stream,
      }),
    );

    const store = useSearchStore();
    await store.search("SSE 테스트");

    expect(store.currentSessionId).toBe(1);
    expect(store.messages).toHaveLength(2);
    expect(store.messages[1].role).toBe("assistant");
    expect(store.messages[1].content).toContain("일반 문자열 토큰");
  });
});

describe("SUGGESTION_TAGS", () => {
  it("추천 태그 4개를 제공해야 한다", () => {
    expect(SUGGESTION_TAGS).toHaveLength(4);
  });

  it("추천 태그 구조가 올바라야 한다", () => {
    SUGGESTION_TAGS.forEach((tag) => {
      expect(tag).toHaveProperty("id");
      expect(tag).toHaveProperty("label");
      expect(tag).toHaveProperty("icon");
      expect(tag).toHaveProperty("iconColor");
    });
  });
});
