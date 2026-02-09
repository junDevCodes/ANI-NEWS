<script setup lang="ts">
/**
 * TheFooter 컴포넌트
 * 하단 푸터 (카테고리 링크, 저작권, 다크모드 토글)
 */
import { useTheme } from '@/composables/useTheme'
import type { FooterLink } from '@/types'

// ============================================
// Composables
// ============================================

const { toggleTheme, themeLabel } = useTheme()

// ============================================
// Emits 정의
// ============================================

const emit = defineEmits<{
  categoryClick: [category: string]
}>()

// ============================================
// 푸터 링크 정의
// ============================================

const footerLinks: FooterLink[] = [
  { label: '정치', href: '#', category: '정치' },
  { label: '경제', href: '#', category: '경제' },
  { label: '사회', href: '#', category: '사회일반' },
  { label: 'IT/테크', href: '#', category: 'IT_과학' }
]

// ============================================
// Methods
// ============================================

/**
 * 카테고리 링크 클릭 핸들러
 */
function handleCategoryClick(event: MouseEvent, link: FooterLink): void {
  event.preventDefault()
  if (link.category) {
    emit('categoryClick', link.category)
  }
}
</script>

<template>
  <footer class="w-full py-6 px-4 sm:px-6 lg:px-8 mb-14 lg:mb-0">
    <div
      class="flex flex-col md:flex-row items-center justify-between gap-4"
    >
      <!-- 카테고리 링크 -->
      <nav
        class="flex items-center gap-8 text-[13px] font-medium text-slate-600 dark:text-slate-400"
        aria-label="카테고리 바로가기"
      >
        <a
          v-for="link in footerLinks"
          :key="link.label"
          :href="link.href"
          class="hover:text-primary transition-colors"
          @click="handleCategoryClick($event, link)"
        >
          {{ link.label }}
        </a>
      </nav>

      <!-- 저작권 및 테마 토글 -->
      <div class="flex items-center gap-4">
        <p class="text-[12px] text-slate-500 dark:text-slate-500">
          © 2026 ANI Intelligence
        </p>

        <!-- 다크모드 토글 버튼 -->
        <div class="flex items-center gap-1">
          <button
            type="button"
            class="p-2 text-slate-500 hover:text-slate-900 dark:hover:text-white transition-colors"
            :aria-label="themeLabel"
            @click="toggleTheme"
          >
            <span class="material-symbols-outlined text-[20px]">contrast</span>
          </button>
        </div>
      </div>
    </div>
  </footer>
</template>
