<script setup lang="ts">
/**
 * SuggestionTags 컴포넌트
 * 추천 검색어 태그 버튼 목록
 */
import type { SuggestionTag } from '@/entities/search'
import Icon from './Icon.vue'

// ============================================
// Props 정의
// ============================================

interface Props {
  /** 추천 태그 목록 */
  tags: SuggestionTag[]
  /** 비활성화 여부 */
  disabled?: boolean
}

withDefaults(defineProps<Props>(), {
  disabled: false
})

// ============================================
// Emits 정의
// ============================================

const emit = defineEmits<{
  tagClick: [tag: SuggestionTag]
}>()

// ============================================
// Methods
// ============================================

/**
 * 태그 클릭 핸들러
 */
function handleTagClick(tag: SuggestionTag): void {
  emit('tagClick', tag)
}
</script>

<template>
  <div class="mt-10 flex flex-wrap justify-center gap-3 max-w-2xl">
    <button v-for="tag in tags" :key="tag.id" type="button" :disabled="disabled"
      class="glass-pill px-5 py-2 rounded-full text-sm font-medium text-slate-700 dark:text-slate-300 flex items-center gap-2 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
      @click="handleTagClick(tag)">
      <Icon :name="tag.icon" :class="['text-[18px]', tag.iconColor]" />
      {{ tag.label }}
    </button>

    <slot name="custom-tag"></slot>
  </div>
</template>
