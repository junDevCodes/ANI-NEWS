import { describe, it, expect, beforeEach, vi } from "vitest";
import { mount } from "@vue/test-utils";
import { setActivePinia, createPinia } from "pinia";
import MainPage from "@/pages/main";

const mockPush = vi.fn();

vi.mock("vue-router", () => ({
  useRouter: () => ({
    push: mockPush,
  }),
}));

const SearchBoxStub = {
  props: ["modelValue", "isLoading", "disabled"],
  emits: [
    "update:modelValue",
    "submit",
    "attachClick",
    "webSearchClick",
    "voiceClick",
  ],
  template: `
    <div>
      <input
        data-testid="search-input"
        :value="modelValue"
        @input="$emit('update:modelValue', $event.target.value)"
      />
      <button data-testid="search-submit" @click="$emit('submit')">검색</button>
    </div>
  `,
};

const globalStubs = {
  TheHeader: { template: "<div />" },
  TheSideNav: { template: "<div />" },
  HeroSection: { template: "<div />" },
  SuggestionTags: { template: "<div />" },
  SearchBox: SearchBoxStub,
};

describe("MainPage", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
    mockPush.mockClear();
  });

  it("검색어 전송 시 채팅 페이지로 쿼리를 포함해 이동해야 한다", async () => {
    const wrapper = mount(MainPage, {
      global: {
        stubs: globalStubs,
      },
    });

    const input = wrapper.get('[data-testid="search-input"]');
    await input.setValue("삼성전자 전망 알려줘");

    const submitButton = wrapper.get('[data-testid="search-submit"]');
    await submitButton.trigger("click");

    expect(mockPush).toHaveBeenCalledTimes(1);
    const pushedArg = mockPush.mock.calls[0][0] as {
      name: string;
      query: { q: string; t: string };
    };

    expect(pushedArg.name).toBe("Chat");
    expect(pushedArg.query.q).toBe("삼성전자 전망 알려줘");
    expect(typeof pushedArg.query.t).toBe("string");
    expect(pushedArg.query.t.length).toBeGreaterThan(0);
  });

  it("공백 검색어는 라우팅하지 않아야 한다", async () => {
    const wrapper = mount(MainPage, {
      global: {
        stubs: globalStubs,
      },
    });

    const input = wrapper.get('[data-testid="search-input"]');
    await input.setValue("   ");

    const submitButton = wrapper.get('[data-testid="search-submit"]');
    await submitButton.trigger("click");

    expect(mockPush).not.toHaveBeenCalled();
  });
});
