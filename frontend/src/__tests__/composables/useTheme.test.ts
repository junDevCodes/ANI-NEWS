/**
 * useTheme Composable 테스트
 */
import { useTheme } from "@/features/theme/model/useTheme";
import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";

// Vue 컴포지션 API의 onMounted를 모킹
vi.mock("vue", async () => {
  const actual = await vi.importActual("vue");
  return {
    ...actual,
    onMounted: vi.fn((callback) => callback()),
  };
});

describe("useTheme", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
    vi.mocked(localStorage.getItem).mockReturnValue(null);
    vi.mocked(localStorage.setItem).mockClear();
  });

  describe("초기화", () => {
    it("mode computed가 정의되어야 한다", () => {
      const { mode } = useTheme();
      expect(mode).toBeDefined();
      expect(mode.value).toBe("light");
    });

    it("isDark computed가 정의되어야 한다", () => {
      const { isDark } = useTheme();
      expect(isDark).toBeDefined();
      expect(isDark.value).toBe(false);
    });

    it("themeIcon computed가 정의되어야 한다", () => {
      const { themeIcon } = useTheme();
      expect(themeIcon).toBeDefined();
    });

    it("themeLabel computed가 정의되어야 한다", () => {
      const { themeLabel } = useTheme();
      expect(themeLabel).toBeDefined();
    });
  });

  describe("themeIcon", () => {
    it("라이트 모드에서는 dark_mode 아이콘을 반환해야 한다", () => {
      const { themeIcon, setMode } = useTheme();
      setMode("light");
      expect(themeIcon.value).toBe("dark_mode");
    });

    it("다크 모드에서는 light_mode 아이콘을 반환해야 한다", () => {
      const { themeIcon, setMode } = useTheme();
      setMode("dark");
      expect(themeIcon.value).toBe("light_mode");
    });
  });

  describe("themeLabel", () => {
    it('라이트 모드에서는 "다크 모드로 전환"을 반환해야 한다', () => {
      const { themeLabel, setMode } = useTheme();
      setMode("light");
      expect(themeLabel.value).toBe("다크 모드로 전환");
    });

    it('다크 모드에서는 "라이트 모드로 전환"을 반환해야 한다', () => {
      const { themeLabel, setMode } = useTheme();
      setMode("dark");
      expect(themeLabel.value).toBe("라이트 모드로 전환");
    });
  });

  describe("setMode", () => {
    it("테마 모드를 변경해야 한다", () => {
      const { mode, setMode } = useTheme();
      setMode("dark");
      expect(mode.value).toBe("dark");
    });
  });

  describe("toggleTheme", () => {
    it("테마를 토글해야 한다", () => {
      const { isDark, toggleTheme, setMode } = useTheme();
      setMode("light");
      expect(isDark.value).toBe(false);

      toggleTheme();
      expect(isDark.value).toBe(true);

      toggleTheme();
      expect(isDark.value).toBe(false);
    });
  });
});
