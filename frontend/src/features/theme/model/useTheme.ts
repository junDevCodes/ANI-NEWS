/**
 * 테마 관리 Composable
 * 다크모드/라이트모드 토글 및 시스템 테마 감지
 */
import { useThemeStore } from "@/features/theme/model/themeStore";
import type { ThemeMode } from "@/types";
import { computed, onMounted } from "vue";

/**
 * 테마 관리 훅
 * @returns 테마 관련 상태 및 메서드
 */
export function useTheme() {
  const themeStore = useThemeStore();

  // ============================================
  // Computed
  // ============================================

  /** 현재 테마 모드 */
  const mode = computed(() => themeStore.mode);

  /** 다크모드 여부 */
  const isDark = computed(() => themeStore.isDark);

  /** 테마 아이콘 (UI 표시용) */
  const themeIcon = computed(() => {
    return isDark.value ? "light_mode" : "dark_mode";
  });

  /** 테마 라벨 (접근성용) */
  const themeLabel = computed(() => {
    return isDark.value ? "라이트 모드로 전환" : "다크 모드로 전환";
  });

  // ============================================
  // Methods
  // ============================================

  /**
   * 테마 모드 설정
   * @param newMode - 새로운 테마 모드
   */
  function setMode(newMode: ThemeMode): void {
    themeStore.setMode(newMode);
  }

  /**
   * 테마 토글 (라이트 <-> 다크)
   */
  function toggleTheme(): void {
    themeStore.toggleTheme();
  }

  // ============================================
  // Lifecycle
  // ============================================

  onMounted(() => {
    // 초기 테마 적용
    themeStore.applyTheme();
    // 시스템 테마 변경 리스너 등록
    themeStore.initSystemThemeListener();
  });

  return {
    mode,
    isDark,
    themeIcon,
    themeLabel,
    setMode,
    toggleTheme,
  };
}
