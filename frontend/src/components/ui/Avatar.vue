<script setup lang="ts">
/**
 * Avatar 컴포넌트
 * 사용자 프로필 이미지 또는 폴백 표시
 */
import { computed } from 'vue'

// ============================================
// Props 정의
// ============================================

interface Props {
  /** 이미지 URL */
  src?: string
  /** 대체 텍스트 */
  alt: string
  /** 아바타 크기 */
  size?: 'sm' | 'md' | 'lg'
  /** 폴백 텍스트 (이미지 없을 때 표시할 이니셜) */
  fallback?: string
}

const props = withDefaults(defineProps<Props>(), {
  size: 'md'
})

// ============================================
// Computed
// ============================================

/** 크기별 클래스 */
const sizeClasses = computed(() => {
  const sizes: Record<string, string> = {
    sm: 'w-6 h-6 text-xs',
    md: 'w-8 h-8 text-sm',
    lg: 'w-10 h-10 text-base'
  }
  return sizes[props.size]
})

/** 폴백 이니셜 (이름의 첫 글자) */
const fallbackInitial = computed(() => {
  if (props.fallback) return props.fallback.charAt(0).toUpperCase()
  if (props.alt) return props.alt.charAt(0).toUpperCase()
  return 'U'
})
</script>

<template>
  <div
    :class="[
      'rounded-full overflow-hidden flex items-center justify-center',
      'ring-2 ring-transparent hover:ring-primary/40 transition-all',
      'bg-slate-200 dark:bg-slate-800',
      sizeClasses
    ]"
  >
    <!-- 이미지가 있는 경우 -->
    <img
      v-if="src"
      :src="src"
      :alt="alt"
      class="w-full h-full object-cover"
      loading="lazy"
    />
    <!-- 폴백 이니셜 -->
    <span
      v-else
      class="font-semibold text-slate-600 dark:text-slate-300"
    >
      {{ fallbackInitial }}
    </span>
  </div>
</template>
