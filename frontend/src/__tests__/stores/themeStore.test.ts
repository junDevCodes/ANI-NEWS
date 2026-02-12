/**
 * themeStore 단위 테스트
 */
import { useThemeStore } from "@/features/theme/model/themeStore";
import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";

describe("ThemeStore", () => {
  beforeEach(() => {
    // 각 테스트 전에 Pinia 인스턴스 초기화
    setActivePinia(createPinia());
    // localStorage Mock 초기화
    vi.mocked(localStorage.getItem).mockReturnValue(null);
    vi.mocked(localStorage.setItem).mockClear();
  });

  describe("초기화", () => {
    it("기본 테마 모드는 light여야 한다", () => {
      const store = useThemeStore();
      expect(store.mode).toBe("light");
    });

    it("localStorage에 저장된 테마를 불러와야 한다", () => {
      vi.mocked(localStorage.getItem).mockReturnValue("dark");
      const store = useThemeStore();
      expect(store.mode).toBe("dark");
    });

    it("잘못된 localStorage 값은 기본값(light)으로 처리해야 한다", () => {
      vi.mocked(localStorage.getItem).mockReturnValue("invalid");
      const store = useThemeStore();
      expect(store.mode).toBe("light");
    });
  });

  describe("isDark computed", () => {
    it("mode가 dark일 때 isDark는 true여야 한다", () => {
      const store = useThemeStore();
      store.setMode("dark");
      expect(store.isDark).toBe(true);
    });

    it("mode가 light일 때 isDark는 false여야 한다", () => {
      const store = useThemeStore();
      store.setMode("light");
      expect(store.isDark).toBe(false);
    });

    it("mode가 system일 때 시스템 설정을 따라야 한다", () => {
      // 시스템이 다크모드인 경우 Mock
      vi.mocked(window.matchMedia).mockReturnValue({
        matches: true,
        media: "(prefers-color-scheme: dark)",
        onchange: null,
        addListener: vi.fn(),
        removeListener: vi.fn(),
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
        dispatchEvent: vi.fn(),
      });

      const store = useThemeStore();
      store.setMode("system");
      expect(store.isDark).toBe(true);
    });
  });

  describe("setMode", () => {
    it("테마 모드를 변경해야 한다", () => {
      const store = useThemeStore();
      store.setMode("dark");
      expect(store.mode).toBe("dark");
    });

    it("테마 변경 시 localStorage에 저장해야 한다", () => {
      const store = useThemeStore();
      store.setMode("dark");
      expect(localStorage.setItem).toHaveBeenCalledWith(
        "ani-theme-mode",
        "dark",
      );
    });
  });

  describe("toggleTheme", () => {
    it("light에서 dark로 토글해야 한다", () => {
      const store = useThemeStore();
      store.setMode("light");
      store.toggleTheme();
      expect(store.mode).toBe("dark");
    });

    it("dark에서 light로 토글해야 한다", () => {
      const store = useThemeStore();
      store.setMode("dark");
      store.toggleTheme();
      expect(store.mode).toBe("light");
    });
  });

  describe("applyTheme", () => {
    it("다크모드일 때 document에 dark 클래스를 추가해야 한다", () => {
      const store = useThemeStore();
      store.setMode("dark");
      store.applyTheme();
      expect(document.documentElement.classList.contains("dark")).toBe(true);
    });

    it("라이트모드일 때 document에서 dark 클래스를 제거해야 한다", () => {
      document.documentElement.classList.add("dark");
      const store = useThemeStore();
      store.setMode("light");
      store.applyTheme();
      expect(document.documentElement.classList.contains("dark")).toBe(false);
    });
  });
});
