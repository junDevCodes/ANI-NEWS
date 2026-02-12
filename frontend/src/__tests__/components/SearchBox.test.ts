/**
 * SearchBox 컴포넌트 테스트
 */
import { describe, it, expect } from "vitest";
import { mount } from "@vue/test-utils";
import SearchBox from "@/pages/main/ui/SearchBox.vue";

describe("SearchBox", () => {
  // IconButton 컴포넌트 스텁
  const globalStubs = {
    IconButton: {
      template: "<button @click=\"$emit('click')\"><slot /></button>",
      props: ["icon", "label", "size", "variant", "ariaLabel"],
    },
  };

  describe("렌더링", () => {
    it("텍스트 영역이 렌더링되어야 한다", () => {
      const wrapper = mount(SearchBox, {
        props: { modelValue: "" },
        global: { stubs: globalStubs },
      });

      const textarea = wrapper.find("textarea");
      expect(textarea.exists()).toBe(true);
    });

    it("기본 placeholder가 표시되어야 한다", () => {
      const wrapper = mount(SearchBox, {
        props: { modelValue: "" },
        global: { stubs: globalStubs },
      });

      const textarea = wrapper.find("textarea");
      expect(textarea.attributes("placeholder")).toContain("뉴스, 경제, 정치");
    });

    it("커스텀 placeholder가 적용되어야 한다", () => {
      const wrapper = mount(SearchBox, {
        props: {
          modelValue: "",
          placeholder: "커스텀 플레이스홀더",
        },
        global: { stubs: globalStubs },
      });

      const textarea = wrapper.find("textarea");
      expect(textarea.attributes("placeholder")).toBe("커스텀 플레이스홀더");
    });

    it("검색 버튼이 렌더링되어야 한다", () => {
      const wrapper = mount(SearchBox, {
        props: { modelValue: "" },
        global: { stubs: globalStubs },
      });

      const submitButton = wrapper.find('button[type="button"]');
      expect(submitButton.exists()).toBe(true);
    });
  });

  describe("v-model", () => {
    it("modelValue가 textarea에 바인딩되어야 한다", () => {
      const wrapper = mount(SearchBox, {
        props: { modelValue: "테스트 검색어" },
        global: { stubs: globalStubs },
      });

      const textarea = wrapper.find("textarea");
      expect((textarea.element as HTMLTextAreaElement).value).toBe(
        "테스트 검색어",
      );
    });

    it("입력 시 update:modelValue 이벤트를 emit해야 한다", async () => {
      const wrapper = mount(SearchBox, {
        props: { modelValue: "" },
        global: { stubs: globalStubs },
      });

      const textarea = wrapper.find("textarea");
      await textarea.setValue("새로운 검색어");

      expect(wrapper.emitted("update:modelValue")).toBeTruthy();
      expect(wrapper.emitted("update:modelValue")?.[0]).toEqual([
        "새로운 검색어",
      ]);
    });
  });

  describe("비활성화", () => {
    it("disabled 시 textarea가 비활성화되어야 한다", () => {
      const wrapper = mount(SearchBox, {
        props: { modelValue: "", disabled: true },
        global: { stubs: globalStubs },
      });

      const textarea = wrapper.find("textarea");
      expect(textarea.attributes("disabled")).toBeDefined();
    });

    it("검색어가 비어있으면 검색 버튼이 비활성화되어야 한다", () => {
      const wrapper = mount(SearchBox, {
        props: { modelValue: "" },
        global: { stubs: globalStubs },
      });

      // 마지막 버튼이 검색 버튼
      const buttons = wrapper.findAll('button[type="button"]');
      const submitButton = buttons[buttons.length - 1];
      expect(submitButton.attributes("disabled")).toBeDefined();
    });

    it("검색어가 있으면 검색 버튼이 활성화되어야 한다", () => {
      const wrapper = mount(SearchBox, {
        props: { modelValue: "테스트" },
        global: { stubs: globalStubs },
      });

      const buttons = wrapper.findAll('button[type="button"]');
      const submitButton = buttons[buttons.length - 1];
      expect(submitButton.attributes("disabled")).toBeUndefined();
    });
  });

  describe("이벤트", () => {
    it("검색 버튼 클릭 시 submit 이벤트를 emit해야 한다", async () => {
      const wrapper = mount(SearchBox, {
        props: { modelValue: "테스트" },
        global: { stubs: globalStubs },
      });

      const buttons = wrapper.findAll('button[type="button"]');
      const submitButton = buttons[buttons.length - 1];
      await submitButton.trigger("click");

      expect(wrapper.emitted("submit")).toBeTruthy();
    });

    it("검색어가 비어있으면 submit 이벤트를 emit하지 않아야 한다", async () => {
      const wrapper = mount(SearchBox, {
        props: { modelValue: "" },
        global: { stubs: globalStubs },
      });

      const buttons = wrapper.findAll('button[type="button"]');
      const submitButton = buttons[buttons.length - 1];
      await submitButton.trigger("click");

      expect(wrapper.emitted("submit")).toBeUndefined();
    });

    it("Enter 키 입력 시 submit 이벤트를 emit해야 한다", async () => {
      const wrapper = mount(SearchBox, {
        props: { modelValue: "테스트" },
        global: { stubs: globalStubs },
      });

      const textarea = wrapper.find("textarea");
      await textarea.trigger("keydown", { key: "Enter" });

      expect(wrapper.emitted("submit")).toBeTruthy();
    });

    it("Shift+Enter 입력 시 submit 이벤트를 emit하지 않아야 한다", async () => {
      const wrapper = mount(SearchBox, {
        props: { modelValue: "테스트" },
        global: { stubs: globalStubs },
      });

      const textarea = wrapper.find("textarea");
      await textarea.trigger("keydown", { key: "Enter", shiftKey: true });

      expect(wrapper.emitted("submit")).toBeUndefined();
    });
  });

  describe("로딩 상태", () => {
    it("isLoading이 true일 때 스피너가 표시되어야 한다", () => {
      const wrapper = mount(SearchBox, {
        props: { modelValue: "테스트", isLoading: true },
        global: { stubs: globalStubs },
      });

      const spinner = wrapper.find("svg.animate-spin");
      expect(spinner.exists()).toBe(true);
    });

    it("isLoading이 false일 때 스피너가 숨겨져야 한다", () => {
      const wrapper = mount(SearchBox, {
        props: { modelValue: "테스트", isLoading: false },
        global: { stubs: globalStubs },
      });

      const spinner = wrapper.find("svg.animate-spin");
      expect(spinner.exists()).toBe(false);
    });
  });
});
