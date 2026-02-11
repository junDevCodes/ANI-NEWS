<script setup lang="ts">
/**
 * WeatherWidget 컴포넌트
 * 날씨 정보 글래스 카드
 */
import type { WeatherInfo } from '@/entities/explore'

// ============================================
// Props 정의
// ============================================

interface Props {
  /** 날씨 정보 */
  weather: WeatherInfo | null
}

defineProps<Props>()
</script>

<template>
  <div
    v-if="weather"
    class="glass-card rounded-2xl p-5 flex items-start justify-between"
  >
    <!-- 좌측: 위치 및 온도 -->
    <div>
      <div class="flex items-center gap-2">
        <span class="material-symbols-outlined text-slate-400">location_on</span>
        <span class="text-sm font-medium">{{ weather.location }}</span>
      </div>
      <div class="mt-4 flex items-end gap-2">
        <span class="text-4xl font-bold">{{ weather.temperature }}°</span>
        <span class="text-slate-400 pb-1">F / C</span>
      </div>
      <p class="text-xs text-slate-400 mt-1">
        {{ weather.condition }} · H: {{ weather.high }}° L: {{ weather.low }}°
      </p>
    </div>

    <!-- 우측: 날씨 아이콘 -->
    <div class="text-right">
      <span class="material-symbols-outlined text-4xl text-slate-300">
        {{ weather.conditionIcon }}
      </span>
    </div>
  </div>

  <!-- 로딩 스켈레톤 -->
  <div
    v-else
    class="glass-card rounded-2xl p-5 animate-pulse"
  >
    <div class="h-4 bg-slate-200 dark:bg-slate-700 rounded w-32 mb-4" />
    <div class="h-10 bg-slate-200 dark:bg-slate-700 rounded w-20 mb-2" />
    <div class="h-3 bg-slate-200 dark:bg-slate-700 rounded w-48" />
  </div>
</template>
