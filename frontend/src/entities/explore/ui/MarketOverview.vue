<script setup lang="ts">
/**
 * MarketOverview 컴포넌트
 * 시장 전망 위젯 (지수 미니차트 포함)
 */
import type { MarketIndex } from '@/entities/market'

// ============================================
// Props 정의
// ============================================

interface Props {
  /** 시장 지수 목록 */
  indices: MarketIndex[]
}

defineProps<Props>()

// ============================================
// 미니 차트 SVG 경로 데이터
// ============================================

/** 각 지수별 미니 차트 경로 */
const CHART_PATHS: Record<string, string> = {
  'S&P Fut...': 'M0 25 Q 25 20, 50 15 T 100 5',
  'NASDAQ F...': 'M0 28 Q 20 20, 40 25 T 100 10',
  Bitcoin: 'M0 30 Q 30 15, 60 20 T 100 5',
  VIX: 'M0 5 Q 30 20, 60 15 T 100 28'
}

// ============================================
// Computed
// ============================================

/**
 * 가격 포맷팅
 */
function formatPrice(index: MarketIndex): string {
  const prefix = index.currency ? `${index.currency}` : ''
  return `${prefix}${index.price.toLocaleString('en-US', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2
  })}`
}

/**
 * 변동률이 하락인지 확인
 */
function isDown(index: MarketIndex): boolean {
  return index.changePercent < 0
}

/**
 * 차트 경로 가져오기
 */
function getChartPath(symbol: string): string {
  return CHART_PATHS[symbol] ?? 'M0 15 Q 25 10, 50 15 T 100 15'
}
</script>

<template>
  <div class="glass-card rounded-2xl p-5 space-y-4">
    <h3 class="text-xs font-bold text-slate-400 uppercase tracking-wider">
      시장 전망
    </h3>

    <div class="grid grid-cols-2 gap-4">
      <div
        v-for="index in indices"
        :key="index.symbol"
        class="space-y-2"
      >
        <!-- 심볼 및 변동률 -->
        <div class="flex justify-between items-center">
          <span class="text-[10px] font-bold">{{ index.symbol }}</span>
          <span
            :class="[
              'text-[10px] font-bold',
              isDown(index) ? 'text-red-500' : 'text-emerald-500'
            ]"
          >
            {{ isDown(index) ? '' : '' }}{{ Math.abs(index.changePercent).toFixed(2) }}%
          </span>
        </div>

        <!-- 가격 -->
        <p class="text-[10px] text-slate-500">
          {{ formatPrice(index) }}
        </p>

        <!-- 미니 차트 -->
        <svg
          :class="['market-chart', { down: isDown(index) }]"
          viewBox="0 0 100 30"
        >
          <path :d="getChartPath(index.symbol)" />
        </svg>
      </div>
    </div>
  </div>
</template>
