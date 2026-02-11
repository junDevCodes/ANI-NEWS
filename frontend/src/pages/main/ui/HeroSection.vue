<script setup lang="ts">
/**
 * HeroSection 컴포넌트
 * 메인 페이지 히어로 섹션 (헤드라인 + 서브텍스트)
 */

// ============================================
// Props 정의
// ============================================

interface Props {
  /** 메인 헤드라인 텍스트 */
  headline?: string
  /** 서브 텍스트 */
  subtext?: string
}

withDefaults(defineProps<Props>(), {
  headline: '무엇이든 물어보세요',
  subtext: '실시간 뉴스 인텔리전스 기반의 정확한 답변'
})
</script>

<template>
  <div class="text-center mb-12 space-y-4">
    <!-- 메인 헤드라인 -->
    <h2
      class="text-4xl md:text-5xl font-extrabold text-slate-900 dark:text-white tracking-tight leading-tight font-display"
    >
      {{ headline }}
    </h2>

    <!-- 서브 텍스트 -->
    <p class="text-base text-slate-500 dark:text-slate-400 font-normal">
      {{ subtext }}
    </p>
  </div>
</template>
