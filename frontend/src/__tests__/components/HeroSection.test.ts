/**
 * HeroSection 컴포넌트 테스트
 */
import { describe, it, expect } from "vitest";
import { mount } from "@vue/test-utils";
import HeroSection from "@/pages/main/ui/HeroSection.vue";

describe("HeroSection", () => {
  describe("렌더링", () => {
    it("컴포넌트가 렌더링되어야 한다", () => {
      const wrapper = mount(HeroSection);
      expect(wrapper.exists()).toBe(true);
    });

    it("기본 헤드라인이 표시되어야 한다", () => {
      const wrapper = mount(HeroSection);
      expect(wrapper.text()).toContain("무엇이든 물어보세요");
    });

    it("기본 서브텍스트가 표시되어야 한다", () => {
      const wrapper = mount(HeroSection);
      expect(wrapper.text()).toContain(
        "실시간 뉴스 인텔리전스 기반의 정확한 답변",
      );
    });
  });

  describe("Props", () => {
    it("커스텀 헤드라인을 받을 수 있어야 한다", () => {
      const wrapper = mount(HeroSection, {
        props: { headline: "커스텀 헤드라인" },
      });

      expect(wrapper.text()).toContain("커스텀 헤드라인");
    });

    it("커스텀 서브텍스트를 받을 수 있어야 한다", () => {
      const wrapper = mount(HeroSection, {
        props: { subtext: "커스텀 서브텍스트" },
      });

      expect(wrapper.text()).toContain("커스텀 서브텍스트");
    });

    it("헤드라인과 서브텍스트를 모두 커스텀할 수 있어야 한다", () => {
      const wrapper = mount(HeroSection, {
        props: {
          headline: "맞춤 헤드라인",
          subtext: "맞춤 서브텍스트",
        },
      });

      expect(wrapper.text()).toContain("맞춤 헤드라인");
      expect(wrapper.text()).toContain("맞춤 서브텍스트");
    });
  });

  describe("스타일", () => {
    it("h2 요소가 있어야 한다", () => {
      const wrapper = mount(HeroSection);
      expect(wrapper.find("h2").exists()).toBe(true);
    });

    it("헤드라인에 큰 폰트 사이즈가 적용되어야 한다", () => {
      // 실제 컴포넌트: text-4xl (모바일 기본 사이즈)
      const wrapper = mount(HeroSection);
      const h2 = wrapper.find("h2");
      expect(h2.classes()).toContain("text-4xl");
    });

    it("text-center 클래스가 적용되어야 한다", () => {
      const wrapper = mount(HeroSection);
      const container = wrapper.find("div");
      expect(container.classes()).toContain("text-center");
    });

    it("mb-12 마진이 적용되어야 한다", () => {
      const wrapper = mount(HeroSection);
      const container = wrapper.find("div");
      expect(container.classes()).toContain("mb-12");
    });
  });

  describe("반응형", () => {
    it("md 화면에서 더 큰 폰트 사이즈가 적용되어야 한다", () => {
      // 실제 컴포넌트: md:text-5xl (md 반응형 사이즈)
      const wrapper = mount(HeroSection);
      const h2 = wrapper.find("h2");
      expect(h2.classes()).toContain("md:text-5xl");
    });
  });

  describe("다크모드", () => {
    it("다크모드 텍스트 색상 클래스가 있어야 한다", () => {
      const wrapper = mount(HeroSection);
      const h2 = wrapper.find("h2");
      expect(h2.classes()).toContain("dark:text-white");
    });

    it("서브텍스트에 다크모드 색상이 적용되어야 한다", () => {
      const wrapper = mount(HeroSection);
      const p = wrapper.find("p");
      expect(p.classes()).toContain("dark:text-slate-400");
    });
  });
});
