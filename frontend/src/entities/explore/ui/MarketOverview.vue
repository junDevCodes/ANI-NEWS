<script setup lang="ts">
/**
 * MarketOverview 컴포넌트
 * 환율 동향 위젯 (Frankfurter API 기반)
 */
import type { ExchangeRate } from '@/entities/explore'

// ============================================
// Props 정의
// ============================================

interface Props {
  /** 환율 목록 */
  rates: ExchangeRate[]
}

defineProps<Props>()

// ============================================
// 유틸리티
// ============================================

/**
 * 환율 값 포맷팅 (통화별 소수점 자리 조정)
 */
function formatRate(rate: ExchangeRate): string {
  // KRW, JPY 등 큰 숫자 통화는 소수점 2자리
  if (rate.rate >= 10) {
    return rate.rate.toLocaleString('ko-KR', {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    })
  }
  // EUR, CNY 등 작은 숫자 통화는 소수점 4자리
  return rate.rate.toLocaleString('ko-KR', {
    minimumFractionDigits: 4,
    maximumFractionDigits: 4,
  })
}

/**
 * 변동률이 하락인지 확인
 * (환율 상승 = 원화 약세 = 빨간색)
 */
function isDown(rate: ExchangeRate): boolean {
  return rate.changePercent < 0
}
</script>

<template>
  <div class="glass-card rounded-2xl p-5 space-y-4">
    <div class="flex items-center justify-between">
      <h3 class="text-xs font-bold text-slate-400 uppercase tracking-wider">
        환율 동향
      </h3>
      <span
        v-if="rates.length > 0 && rates[0].updatedAt"
        class="text-[10px] text-slate-400"
      >
        {{ rates[0].updatedAt }}
      </span>
    </div>

    <div class="space-y-3">
      <div
        v-for="rate in rates"
        :key="rate.currency"
        class="flex items-center justify-between"
      >
        <!-- 좌측: 국기 + 통화 정보 -->
        <div class="flex items-center gap-2.5">
          <span class="text-base">{{ rate.flag }}</span>
          <div>
            <p class="text-xs font-bold">
              USD/{{ rate.currency }}
            </p>
            <p class="text-[10px] text-slate-400">
              {{ rate.name }}
            </p>
          </div>
        </div>

        <!-- 우측: 환율 값 + 변동률 -->
        <div class="text-right">
          <p class="text-xs font-bold tabular-nums">
            {{ formatRate(rate) }}
          </p>
          <p
            v-if="rate.changePercent !== 0"
            :class="[
              'text-[10px] font-medium',
              isDown(rate) ? 'text-emerald-500' : 'text-red-500'
            ]"
          >
            {{ rate.changePercent > 0 ? '+' : '' }}{{ rate.changePercent.toFixed(2) }}%
          </p>
          <p
            v-else
            class="text-[10px] text-slate-400"
          >
            -
          </p>
        </div>
      </div>
    </div>

    <!-- 기준 표시 -->
    <p class="text-[9px] text-slate-400 text-center">
      1 USD 기준 · ECB 데이터
    </p>
  </div>
</template>
