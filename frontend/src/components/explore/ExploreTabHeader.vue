<script setup lang="ts">
/**
 * ExploreTabHeader 컴포넌트
 * 탐색 페이지 카테고리 탭 헤더 (추천, 상위, 테크 & 과학)
 */
import type { ExploreTab } from '@/types'

// ============================================
// Props 정의
// ============================================

interface Props {
  /** 탭 목록 */
  tabs: ExploreTab[]
  /** 현재 활성 탭 ID */
  activeTabId: string
}

defineProps<Props>()

// ============================================
// Emits 정의
// ============================================

const emit = defineEmits<{
  tabChange: [tabId: string]
  filterClick: []
}>()

// ============================================
// Methods
// ============================================

/**
 * 탭 클릭 핸들러
 */
function handleTabClick(tabId: string): void {
  emit('tabChange', tabId)
}
</script>

<template>
  <header
    class="sticky top-14 w-full z-30 px-4 sm:px-6 lg:px-8 py-3 bg-white/95 dark:bg-slate-950/95 backdrop-blur-sm border-b border-slate-200 dark:border-slate-800"
  >
    <div class="flex items-center justify-between">
      <!-- 카테고리 탭 -->
      <div class="flex items-center gap-6">
        <button
          v-for="tab in tabs"
          :key="tab.id"
          type="button"
          :class="[
            'text-sm font-medium transition-colors cursor-pointer',
            activeTabId === tab.id
              ? 'font-bold text-slate-900 dark:text-white border-b-2 border-slate-900 dark:border-white pb-1'
              : 'text-slate-500 hover:text-slate-900 dark:hover:text-white'
          ]"
          @click="handleTabClick(tab.id)"
        >
          <span class="flex items-center gap-1">
            {{ tab.label }}
            <span
              v-if="tab.hasDropdown"
              class="material-symbols-outlined text-sm"
            >
              expand_more
            </span>
          </span>
        </button>
      </div>

      <!-- 필터 버튼 -->
      <div class="flex items-center">
        <button
          type="button"
          class="p-2 text-slate-400 hover:text-slate-600 dark:hover:text-slate-300 transition-colors"
          aria-label="필터"
          disabled
          @click="$emit('filterClick')"
        >
          <span class="material-symbols-outlined">tune</span>
        </button>
      </div>
    </div>
  </header>
</template>
