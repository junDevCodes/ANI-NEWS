import { useChatStore } from "@/entities/chat/model/chatStore";
import { useChatBootstrap } from "@/features/chat/model/useChatBootstrap";
import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { defineComponent, reactive } from "vue";

const mockReplace = vi.fn().mockResolvedValue(undefined);
const routeState = reactive<{ query: { q?: string; t?: string } }>({
  query: {
    q: "오늘의 경제 뉴스 요약",
    t: "1700000000000",
  },
});

vi.mock("vue-router", () => ({
  useRoute: () => routeState,
  useRouter: () => ({
    replace: mockReplace,
  }),
}));

describe("useChat 라우트 부트스트랩", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
    mockReplace.mockClear();
    routeState.query = {
      q: "오늘의 경제 뉴스 요약",
      t: "1700000000000",
    };
  });

  it("q 쿼리가 있으면 새 채팅을 시작하고 메시지를 전송해야 한다", async () => {
    const store = useChatStore();
    const loadSessionsSpy = vi
      .spyOn(store, "loadSessions")
      .mockResolvedValue(undefined);
    const startNewChatSpy = vi
      .spyOn(store, "startNewChat")
      .mockImplementation(() => {});
    const sendSpy = vi
      .spyOn(store, "sendMessageWithContent")
      .mockResolvedValue(undefined);

    const Harness = defineComponent({
      setup() {
        useChatBootstrap();
        return {};
      },
      template: "<div />",
    });

    mount(Harness);
    await flushPromises();

    expect(loadSessionsSpy).toHaveBeenCalledTimes(1);
    expect(startNewChatSpy).toHaveBeenCalledTimes(1);
    expect(sendSpy).toHaveBeenCalledTimes(1);
    expect(sendSpy).toHaveBeenCalledWith("오늘의 경제 뉴스 요약");
    expect(mockReplace).toHaveBeenCalledTimes(1);
    expect(mockReplace).toHaveBeenCalledWith({ query: {} });
  });

  it("q 쿼리가 없으면 자동 전송하지 않아야 한다", async () => {
    routeState.query = { t: "1700000000001" };

    const store = useChatStore();
    const sendSpy = vi
      .spyOn(store, "sendMessageWithContent")
      .mockResolvedValue(undefined);
    vi.spyOn(store, "loadSessions").mockResolvedValue(undefined);

    const Harness = defineComponent({
      setup() {
        useChatBootstrap();
        return {};
      },
      template: "<div />",
    });

    mount(Harness);
    await flushPromises();

    expect(sendSpy).not.toHaveBeenCalled();
    expect(mockReplace).not.toHaveBeenCalled();
  });
});
