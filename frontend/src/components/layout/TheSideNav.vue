<script setup lang="ts">
/**
 * TheSideNav 컴포넌트
 * 데스크톱: 좌측 고정 네비게이션 바
 * 모바일: 하단 고정 네비게이션 바
 * 모든 메뉴는 인증 상태와 무관하게 항상 표시
 */
import type { NavItem } from '@/types'

// ============================================
// Props 정의
// ============================================

interface Props {
  /** 현재 활성화된 메뉴 ID */
  activeId?: string
}

const props = withDefaults(defineProps<Props>(), {
  activeId: 'home'
})

// ============================================
// Emits 정의
// ============================================

const emit = defineEmits<{
  navigate: [item: NavItem]
}>()

// ============================================
// 네비게이션 아이템 정의
// ============================================

/** 네비게이션 아이템 (인증 상태 무관 항상 표시) */
const navItems: NavItem[] = [
  {
    id: 'home',
    icon: 'home',
    label: '홈',
    to: '/'
  },
  {
    id: 'explore',
    icon: 'explore',
    label: '탐색',
    to: '/explore'
  },
  {
    id: 'history',
    icon: 'history',
    label: '히스토리',
    to: '/history'
  }
]

// ============================================
// Computed
// ============================================

/**
 * 현재 활성 아이템인지 확인
 */
function isActive(itemId: string): boolean {
  return props.activeId === itemId
}

// ============================================
// Methods
// ============================================

/**
 * 네비게이션 아이템 클릭 핸들러
 */
function handleNavClick(item: NavItem): void {
  emit('navigate', item)
}
</script>

<template>
  <!-- 데스크톱 사이드 네비게이션 -->
  <nav
    class="fixed left-0 top-1/2 -translate-y-1/2 z-40 hidden lg:flex flex-col gap-6 pl-3 pr-1"
    aria-label="메인 네비게이션"
  >
    <div
      class="flex flex-col gap-2 p-1.5 rounded-xl bg-white/80 dark:bg-slate-900/80 backdrop-blur-md shadow-sm"
    >
      <button
        v-for="item in navItems"
        :key="item.id"
        type="button"
        :class="[
          'p-2.5 rounded-lg transition-colors duration-150',
          'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50',
          isActive(item.id)
            ? 'bg-slate-100 dark:bg-slate-800 text-slate-900 dark:text-white'
            : 'hover:bg-slate-50 dark:hover:bg-slate-800/50 text-slate-500 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white'
        ]"
        :aria-label="item.label"
        :aria-current="isActive(item.id) ? 'page' : undefined"
        @click="handleNavClick(item)"
      >
        <span class="material-symbols-outlined">{{ item.icon }}</span>
      </button>
    </div>
  </nav>

  <!-- 모바일 하단 네비게이션 -->
  <nav
    class="fixed bottom-0 left-0 right-0 z-40 lg:hidden bg-white dark:bg-slate-950 border-t border-slate-200 dark:border-slate-800 px-2 pb-safe"
    aria-label="모바일 네비게이션"
  >
    <div class="flex items-center justify-around h-14">
      <button
        v-for="item in navItems"
        :key="item.id"
        type="button"
        :class="[
          'flex flex-col items-center justify-center gap-0.5 px-4 py-1.5 transition-colors duration-150',
          isActive(item.id)
            ? 'text-slate-900 dark:text-white'
            : 'text-slate-400 dark:text-slate-500'
        ]"
        @click="handleNavClick(item)"
      >
        <span class="material-symbols-outlined text-xl">{{ item.icon }}</span>
        <span class="text-[10px] mt-0.5">{{ item.label }}</span>
      </button>
    </div>
  </nav>
</template>
