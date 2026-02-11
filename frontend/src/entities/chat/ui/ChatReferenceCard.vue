<script setup lang="ts">
/**
 * ChatReferenceCard 컴포넌트
 * 채팅 응답에 포함된 참조 기사 링크 카드
 */
import type { ChatReference } from '@/entities/chat'

// ============================================
// Props 정의
// ============================================

interface Props {
  /** 참조 기사 정보 */
  reference: ChatReference
}

defineProps<Props>()
</script>

<template>
  <a
    :href="reference.url"
    target="_blank"
    rel="noopener noreferrer"
    class="flex items-center gap-3 px-3 py-2.5 rounded-lg bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors duration-150 group"
  >
    <!-- 기사 아이콘 -->
    <span class="material-symbols-outlined text-lg text-slate-400 dark:text-slate-500 shrink-0">
      article
    </span>

    <!-- 제목 + 카테고리 -->
    <div class="flex-1 min-w-0">
      <p class="text-sm text-slate-700 dark:text-slate-300 truncate group-hover:text-primary transition-colors">
        {{ reference.title }}
      </p>
      <span
        v-if="reference.category"
        class="inline-block mt-0.5 text-[10px] text-slate-400 dark:text-slate-500"
      >
        {{ reference.category }}
      </span>
    </div>

    <!-- 외부 링크 아이콘 -->
    <span class="material-symbols-outlined text-base text-slate-300 dark:text-slate-600 group-hover:text-primary shrink-0 transition-colors">
      open_in_new
    </span>
  </a>
</template>
