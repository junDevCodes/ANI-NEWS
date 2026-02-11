<script setup lang="ts">
/**
 * ChatEmptyState 컴포넌트
 * 대화가 없을 때 표시되는 초기 화면 (AI 아이콘 + 추천 태그)
 */
import { SuggestionTags } from "@/shared/ui";
import type { SuggestionTag } from "@/entities/search";

// ============================================
// Props 정의
// ============================================

interface Props {
  /** 추천 태그 목록 */
  suggestionTags: SuggestionTag[];
  /** 태그 비활성화 여부 */
  disabled?: boolean;
}

withDefaults(defineProps<Props>(), {
  disabled: false,
});

// ============================================
// Emits 정의
// ============================================

const emit = defineEmits<{
  "tag-click": [tag: SuggestionTag];
}>();
</script>

<template>
  <div class="flex-1 flex flex-col items-center justify-center px-6 py-12">
    <!-- AI 아이콘 -->
    <div
      class="w-16 h-16 rounded-2xl bg-primary/10 flex items-center justify-center mb-6"
    >
      <span class="material-symbols-outlined text-3xl text-primary">
        smart_toy
      </span>
    </div>

    <!-- 제목 -->
    <h2 class="text-xl font-bold text-slate-900 dark:text-white mb-2">
      ANI 뉴스 AI
    </h2>

    <!-- 설명 -->
    <p
      class="text-sm text-slate-500 dark:text-slate-400 text-center max-w-md mb-8"
    >
      최신 뉴스에 대해 질문하고, 맞춤형 분석과 인사이트를 받아보세요.
    </p>

    <!-- 추천 태그 -->
    <SuggestionTags
      :tags="suggestionTags"
      :disabled="disabled"
      @tag-click="(tag) => emit('tag-click', tag)"
    />
  </div>
</template>
