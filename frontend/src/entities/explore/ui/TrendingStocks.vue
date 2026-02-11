<script setup lang="ts">
/**
 * TrendingStocks 컴포넌트
 * 트렌드 기업 목록 위젯
 */
import type { RelatedStock } from '@/entities/market'

// ============================================
// Props 정의
// ============================================

interface Props {
  /** 트렌드 기업 목록 */
  stocks: RelatedStock[]
}

defineProps<Props>()

// ============================================
// Emits 정의
// ============================================

defineEmits<{
  stockClick: [symbol: string]
}>()

// ============================================
// 유틸리티
// ============================================

/** 심볼 첫 글자로 배지 색상 매핑 */
const BADGE_COLORS: Record<string, string> = {
  E: 'bg-red-100 text-red-600',
  A: 'bg-slate-100 text-slate-600',
  G: 'bg-blue-100 text-blue-600',
  N: 'bg-indigo-100 text-indigo-600',
  S: 'bg-emerald-100 text-emerald-600',
  M: 'bg-amber-100 text-amber-600',
  T: 'bg-purple-100 text-purple-600'
}

/**
 * 심볼의 첫 글자로 배지 색상 클래스 반환
 */
function getBadgeColor(name: string): string {
  const firstChar = name.charAt(0).toUpperCase()
  return BADGE_COLORS[firstChar] ?? 'bg-slate-100 text-slate-600'
}

/**
 * 가격 포맷팅
 */
function formatPrice(price: number): string {
  return `US$${price.toLocaleString('en-US', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2
  })}`
}
</script>

<template>
  <div class="glass-card rounded-2xl p-5 space-y-5">
    <h3 class="text-xs font-bold text-slate-400 uppercase tracking-wider">
      트렌드 기업
    </h3>

    <div class="space-y-4">
      <div
        v-for="stock in stocks"
        :key="stock.symbol"
        class="flex items-center justify-between group cursor-pointer"
        @click="$emit('stockClick', stock.symbol)"
      >
        <!-- 좌측: 배지 및 기업명 -->
        <div class="flex items-center gap-3">
          <div
            :class="[
              'w-8 h-8 rounded-full flex items-center justify-center font-bold text-xs',
              getBadgeColor(stock.name)
            ]"
          >
            {{ stock.name.charAt(0) }}
          </div>
          <div>
            <p class="text-xs font-bold group-hover:text-primary transition-colors">
              {{ stock.name }}
            </p>
            <p class="text-[10px] text-slate-400 uppercase">
              {{ stock.symbol }}
            </p>
          </div>
        </div>

        <!-- 우측: 가격 및 변동률 -->
        <div class="text-right">
          <p class="text-xs font-bold">
            {{ formatPrice(stock.price) }}
          </p>
          <p
            :class="[
              'text-[10px]',
              stock.changePercent >= 0 ? 'text-emerald-500' : 'text-red-500'
            ]"
          >
            {{ stock.changePercent >= 0 ? '+' : '' }}{{ stock.changePercent.toFixed(2) }}%
          </p>
        </div>
      </div>
    </div>
  </div>
</template>
