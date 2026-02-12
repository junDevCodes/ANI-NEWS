<script setup lang="ts">
/**
 * ChatReferenceCard 컴포넌트
 * 채팅 응답에 포함된 참조 기사 링크 카드
 * 내부 링크(/news/*)는 라우터 네비게이션, 외부 링크는 새 탭으로 열기
 */
import { computed } from 'vue'
import { RouterLink } from 'vue-router'
import type { ChatReference } from '@/entities/chat'
import Icon from '@/shared/ui/Icon.vue'

// ============================================
// Props 정의
// ============================================

interface Props {
  /** 참조 기사 정보 */
  reference: ChatReference
}

const props = defineProps<Props>()

// ============================================
// 내부/외부 링크 판별
// ============================================

/** /news/ 접두사로 시작하면 내부 링크 */
const isInternalLink = computed(() => props.reference.url.startsWith('/news/'))
</script>

<template>
  <!-- 내부 링크: RouterLink 사용 -->
  <RouterLink
    v-if="isInternalLink"
    :to="reference.url"
    class="flex items-center gap-3 px-3.5 py-2.5 rounded-xl bg-slate-50 dark:bg-slate-800/40 border border-slate-200/80 dark:border-slate-700/60 hover:bg-slate-100 dark:hover:bg-slate-800 hover:border-slate-300 dark:hover:border-slate-600 transition-all duration-150 group"
  >
    <!-- 기사 아이콘 -->
    <span class="material-symbols-outlined text-lg text-slate-400 dark:text-slate-500 shrink-0 group-hover:text-primary transition-colors">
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

    <!-- 내부 링크 화살표 -->
    <span class="material-symbols-outlined text-base text-slate-300 dark:text-slate-600 group-hover:text-primary shrink-0 transition-colors">
      chevron_right
    </span>
  </RouterLink>

  <!-- 외부 링크: a 태그 사용 -->
  <a
    v-else
    :href="reference.url"
    target="_blank"
    rel="noopener noreferrer"
    class="flex items-center gap-3 px-3.5 py-2.5 rounded-xl bg-slate-50 dark:bg-slate-800/40 border border-slate-200/80 dark:border-slate-700/60 hover:bg-slate-100 dark:hover:bg-slate-800 hover:border-slate-300 dark:hover:border-slate-600 transition-all duration-150 group"
  >
    <!-- 기사 아이콘 -->
    <Icon name="article" class="text-lg text-slate-400 dark:text-slate-500 shrink-0 group-hover:text-primary transition-colors" />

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
    <Icon
      name="open_in_new"
      class="text-base text-slate-300 dark:text-slate-600 group-hover:text-primary shrink-0 transition-colors"
    />
  </a>
</template>
