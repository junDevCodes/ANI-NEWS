import { describe, expect, it } from "vitest";
import { mount } from "@vue/test-utils";
import ChatMessageList from "@/widgets/chat-message-list/ui/ChatMessageList.vue";
import type { ChatMessage } from "@/entities/chat";

const baseMessage: ChatMessage = {
  id: "msg-1",
  role: "user",
  content: "경제 브리핑",
  timestamp: new Date().toISOString(),
};

function mountList(props: Record<string, unknown> = {}) {
  return mount(ChatMessageList, {
    props: {
      messages: [baseMessage],
      ...props,
    },
    global: {
      stubs: {
        ChatMessageBubble: {
          template: "<div class='chat-bubble-stub' />",
          props: ["message", "isStreaming", "references"],
        },
      },
    },
  });
}

describe("ChatMessageList", () => {
  it("응답 대기 중일 때 로딩 버블을 표시한다", () => {
    const wrapper = mountList({
      isLoading: true,
      isStreaming: false,
      pipelineStatus: { step: "searching" },
    });

    expect(wrapper.find("[role='status']").exists()).toBe(true);
    expect(wrapper.text()).toContain("관련 뉴스를 찾고 있어요...");
  });

  it("대기 상태가 아니면 로딩 버블을 표시하지 않는다", () => {
    const wrapper = mountList({
      isLoading: false,
      isStreaming: false,
      pipelineStatus: { step: "idle" },
    });

    expect(wrapper.find("[role='status']").exists()).toBe(false);
  });

  it("스트리밍 시작 직후 토큰이 없을 때도 로딩 버블을 유지한다", () => {
    const wrapper = mountList({
      isLoading: false,
      isStreaming: true,
      streamingContent: "",
      pipelineStatus: { step: "generating" },
    });

    expect(wrapper.find("[role='status']").exists()).toBe(true);
    expect(wrapper.text()).toContain("답변을 정리하고 있어요...");
  });
});
