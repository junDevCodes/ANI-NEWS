<script setup lang="ts">
/**
 * TrendingStocks 컴포넌트
 * 암호화폐 시세 위젯 (Blockchain.info API 기반)
 */
import type { CryptoPrice } from '@/entities/explore'
import Icon from '@/shared/ui/Icon.vue'

// ============================================
// Props 정의
// ============================================

interface Props {
  /** 암호화폐 가격 목록 */
  cryptoPrices: CryptoPrice[]
}

defineProps<Props>()

// ============================================
// 유틸리티
// ============================================

/**
 * 원화 가격 포맷팅 (억 단위 축약)
 */
function formatKrwPrice(price: number): string {
  if (price >= 100_000_000) {
    const eok = price / 100_000_000
    return `${eok.toLocaleString('ko-KR', { maximumFractionDigits: 2 })}억원`
  }
  return `₩${price.toLocaleString('ko-KR', { maximumFractionDigits: 0 })}`
}

/**
 * 달러 가격 포맷팅
 */
function formatUsdPrice(price: number): string {
  return `$${price.toLocaleString('en-US', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`
}
</script>

<template>
  <div class="glass-card rounded-2xl p-5 space-y-5">
    <h3 class="text-xs font-bold text-slate-400 uppercase tracking-wider">
      암호화폐
    </h3>

    <div class="space-y-4">
      <div
        v-for="crypto in cryptoPrices"
        :key="crypto.symbol"
        class="space-y-2"
      >
        <!-- 상단: 아이콘 + 이름 + 심볼 + 변동률 -->
        <div class="flex items-center justify-between">
          <div class="flex items-center gap-2.5">
            <div class="w-8 h-8 rounded-full bg-amber-100 flex items-center justify-center">
              <Icon :name="crypto.icon" class="text-amber-600 text-sm" />
            </div>
            <div>
              <p class="text-xs font-bold">
                {{ crypto.name }}
              </p>
              <p class="text-[10px] text-slate-400">
                {{ crypto.symbol }}
              </p>
            </div>
          </div>
          <span
            v-if="crypto.changePercent !== 0"
            :class="[
              'text-[10px] font-bold px-1.5 py-0.5 rounded',
              crypto.changePercent >= 0
                ? 'bg-emerald-50 text-emerald-600'
                : 'bg-red-50 text-red-600'
            ]"
          >
            {{ crypto.changePercent >= 0 ? '+' : '' }}{{ crypto.changePercent.toFixed(2) }}%
          </span>
          <span
            v-else
            class="text-[10px] text-slate-400 px-1.5 py-0.5"
          >
            -
          </span>
        </div>

        <!-- 하단: KRW + USD 가격 -->
        <div class="flex items-baseline justify-between pl-[42px]">
          <p class="text-sm font-bold tabular-nums">
            {{ formatKrwPrice(crypto.priceKrw) }}
          </p>
          <p class="text-[10px] text-slate-400 tabular-nums">
            {{ formatUsdPrice(crypto.priceUsd) }}
          </p>
        </div>
      </div>
    </div>

    <!-- 데이터 출처 -->
    <p class="text-[9px] text-slate-400 text-center">
      15분 지연 · Blockchain.info
    </p>
  </div>
</template>
