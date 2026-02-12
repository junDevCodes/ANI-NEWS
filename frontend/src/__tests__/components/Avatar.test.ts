/**
 * Avatar 컴포넌트 테스트
 */
import { describe, it, expect } from "vitest";
import { mount } from "@vue/test-utils";
import Avatar from "@/shared/ui/Avatar.vue";

describe("Avatar", () => {
  describe("이미지 렌더링", () => {
    it("src가 있으면 이미지를 렌더링해야 한다", () => {
      const wrapper = mount(Avatar, {
        props: {
          src: "https://example.com/avatar.jpg",
          alt: "사용자 이름",
        },
      });

      const img = wrapper.find("img");
      expect(img.exists()).toBe(true);
      expect(img.attributes("src")).toBe("https://example.com/avatar.jpg");
      expect(img.attributes("alt")).toBe("사용자 이름");
    });

    it("src가 없으면 폴백 이니셜을 표시해야 한다", () => {
      const wrapper = mount(Avatar, {
        props: {
          alt: "홍길동",
        },
      });

      const img = wrapper.find("img");
      expect(img.exists()).toBe(false);

      const fallback = wrapper.find("span");
      expect(fallback.exists()).toBe(true);
      expect(fallback.text()).toBe("홍");
    });
  });

  describe("폴백 이니셜", () => {
    it("fallback prop이 있으면 해당 값의 첫 글자를 표시해야 한다", () => {
      const wrapper = mount(Avatar, {
        props: {
          alt: "테스트",
          fallback: "사용자",
        },
      });

      const fallback = wrapper.find("span");
      expect(fallback.text()).toBe("사");
    });

    it("이니셜은 대문자로 표시되어야 한다", () => {
      const wrapper = mount(Avatar, {
        props: {
          alt: "user",
        },
      });

      const fallback = wrapper.find("span");
      expect(fallback.text()).toBe("U");
    });

    it("alt와 fallback이 모두 없으면 U를 표시해야 한다", () => {
      const wrapper = mount(Avatar, {
        props: {
          alt: "",
        },
      });

      const fallback = wrapper.find("span");
      expect(fallback.text()).toBe("U");
    });
  });

  describe("크기 (size)", () => {
    it("기본 크기는 md여야 한다", () => {
      const wrapper = mount(Avatar, {
        props: { alt: "테스트" },
      });

      expect(wrapper.classes()).toContain("w-8");
      expect(wrapper.classes()).toContain("h-8");
    });

    it("sm 크기가 적용되어야 한다", () => {
      const wrapper = mount(Avatar, {
        props: { alt: "테스트", size: "sm" },
      });

      expect(wrapper.classes()).toContain("w-6");
      expect(wrapper.classes()).toContain("h-6");
    });

    it("lg 크기가 적용되어야 한다", () => {
      const wrapper = mount(Avatar, {
        props: { alt: "테스트", size: "lg" },
      });

      expect(wrapper.classes()).toContain("w-10");
      expect(wrapper.classes()).toContain("h-10");
    });
  });

  describe("스타일", () => {
    it("원형 모양이어야 한다", () => {
      const wrapper = mount(Avatar, {
        props: { alt: "테스트" },
      });

      expect(wrapper.classes()).toContain("rounded-full");
    });

    it("오버플로우가 숨겨져야 한다", () => {
      const wrapper = mount(Avatar, {
        props: { alt: "테스트" },
      });

      expect(wrapper.classes()).toContain("overflow-hidden");
    });
  });
});
