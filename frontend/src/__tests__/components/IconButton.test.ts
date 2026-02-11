/**
 * IconButton 컴포넌트 테스트
 */
import { describe, it, expect } from "vitest";
import { mount } from "@vue/test-utils";
import IconButton from "@/shared/ui/IconButton.vue";

describe("IconButton", () => {
  describe("렌더링", () => {
    it("아이콘이 올바르게 렌더링되어야 한다", () => {
      const wrapper = mount(IconButton, {
        props: {
          icon: "home",
        },
      });

      const iconSpan = wrapper.find(".material-symbols-outlined");
      expect(iconSpan.exists()).toBe(true);
      expect(iconSpan.text()).toBe("home");
    });

    it("라벨이 있으면 표시되어야 한다", () => {
      const wrapper = mount(IconButton, {
        props: {
          icon: "add",
          label: "추가",
        },
      });

      expect(wrapper.text()).toContain("추가");
    });

    it("aria-label이 설정되어야 한다", () => {
      const wrapper = mount(IconButton, {
        props: {
          icon: "settings",
          ariaLabel: "설정 열기",
        },
      });

      expect(wrapper.attributes("aria-label")).toBe("설정 열기");
    });
  });

  describe("크기 (size)", () => {
    it("기본 크기는 md여야 한다", () => {
      const wrapper = mount(IconButton, {
        props: { icon: "home" },
      });

      expect(wrapper.classes()).toContain("p-2.5");
    });

    it("sm 크기가 적용되어야 한다", () => {
      const wrapper = mount(IconButton, {
        props: { icon: "home", size: "sm" },
      });

      expect(wrapper.classes()).toContain("p-1.5");
    });

    it("lg 크기가 적용되어야 한다", () => {
      const wrapper = mount(IconButton, {
        props: { icon: "home", size: "lg" },
      });

      expect(wrapper.classes()).toContain("p-3");
    });
  });

  describe("변형 (variant)", () => {
    it("기본 변형은 ghost여야 한다", () => {
      const wrapper = mount(IconButton, {
        props: { icon: "home" },
      });

      expect(wrapper.classes()).toContain("text-slate-500");
    });

    it("solid 변형이 적용되어야 한다", () => {
      const wrapper = mount(IconButton, {
        props: { icon: "home", variant: "solid" },
      });

      expect(wrapper.classes()).toContain("bg-slate-900");
    });

    it("outline 변형이 적용되어야 한다", () => {
      const wrapper = mount(IconButton, {
        props: { icon: "home", variant: "outline" },
      });

      expect(wrapper.classes()).toContain("border");
    });
  });

  describe("비활성화", () => {
    it("disabled 속성이 적용되어야 한다", () => {
      const wrapper = mount(IconButton, {
        props: { icon: "home", disabled: true },
      });

      expect(wrapper.attributes("disabled")).toBeDefined();
    });

    it("비활성화 시 클릭 이벤트가 발생하지 않아야 한다", async () => {
      const wrapper = mount(IconButton, {
        props: { icon: "home", disabled: true },
      });

      await wrapper.trigger("click");
      expect(wrapper.emitted("click")).toBeUndefined();
    });
  });

  describe("이벤트", () => {
    it("클릭 시 click 이벤트를 emit해야 한다", async () => {
      const wrapper = mount(IconButton, {
        props: { icon: "home" },
      });

      await wrapper.trigger("click");
      expect(wrapper.emitted("click")).toHaveLength(1);
    });

    it("클릭 이벤트에 MouseEvent가 포함되어야 한다", async () => {
      const wrapper = mount(IconButton, {
        props: { icon: "home" },
      });

      await wrapper.trigger("click");
      const emitted = wrapper.emitted("click");
      expect(emitted?.[0][0]).toBeInstanceOf(MouseEvent);
    });
  });
});
