/**
 * 테마 스토어
 * 다크모드/라이트모드 상태 관리
 */
import { defineStore } from 'pinia'
import { ref, computed, watch } from 'vue'
import type { ThemeMode } from '@/types'

/** 로컬 스토리지 키 */
const THEME_STORAGE_KEY = 'ani-theme-mode'

export const useThemeStore = defineStore('theme', () => {
  // ============================================
  // 상태 (State)
  // ============================================

  /** 현재 테마 모드 */
  const mode = ref<ThemeMode>(getInitialTheme())

  // ============================================
  // Getters
  // ============================================

  /** 현재 다크모드 여부 */
  const isDark = computed(() => {
    if (mode.value === 'system') {
      return window.matchMedia('(prefers-color-scheme: dark)').matches
    }
    return mode.value === 'dark'
  })

  // ============================================
  // Actions
  // ============================================

  /**
   * 테마 모드 설정
   * @param newMode - 새로운 테마 모드
   */
  function setMode(newMode: ThemeMode): void {
    mode.value = newMode
    localStorage.setItem(THEME_STORAGE_KEY, newMode)
    applyTheme()
  }

  /**
   * 테마 토글 (라이트 <-> 다크)
   */
  function toggleTheme(): void {
    const newMode = isDark.value ? 'light' : 'dark'
    setMode(newMode)
  }

  /**
   * DOM에 테마 클래스 적용
   */
  function applyTheme(): void {
    const root = document.documentElement
    if (isDark.value) {
      root.classList.add('dark')
    } else {
      root.classList.remove('dark')
    }
  }

  /**
   * 시스템 테마 변경 감지 리스너 등록
   */
  function initSystemThemeListener(): void {
    const mediaQuery = window.matchMedia('(prefers-color-scheme: dark)')
    mediaQuery.addEventListener('change', () => {
      if (mode.value === 'system') {
        applyTheme()
      }
    })
  }

  // ============================================
  // 초기화
  // ============================================

  /**
   * 초기 테마 모드 가져오기
   */
  function getInitialTheme(): ThemeMode {
    const stored = localStorage.getItem(THEME_STORAGE_KEY)
    if (stored && ['light', 'dark', 'system'].includes(stored)) {
      return stored as ThemeMode
    }
    return 'light'
  }

  // 테마 변경 시 자동 적용
  watch(isDark, () => {
    applyTheme()
  }, { immediate: true })

  return {
    // 상태
    mode,
    // Getters
    isDark,
    // Actions
    setMode,
    toggleTheme,
    applyTheme,
    initSystemThemeListener
  }
})
