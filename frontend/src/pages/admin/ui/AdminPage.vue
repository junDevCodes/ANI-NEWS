<script setup lang="ts">
/**
 * 관리자 플랫폼 통계 대시보드
 *
 * KPI 카드, 사용자 추이 차트, 카테고리 분포, 인기 기사 Top 10,
 * 시스템 상태를 표시한다.
 */

import { onMounted, computed } from "vue";
import { useAdminStatsStore } from "@/features/admin-stats";
import Icon from "@/shared/ui/Icon.vue";
import AdminDashboard from "@/widgets/admin-dashboard/ui/AdminDashboard.vue";

// ============================================================
// 스토어 & 데이터
// ============================================================

const store = useAdminStatsStore();

onMounted(() => {
  store.fetchAll();
});

// ── 기간 탭 ──
const periods = [
  { label: "7일", value: "7d" },
  { label: "30일", value: "30d" },
  { label: "90일", value: "90d" },
];

function selectPeriod(value: string) {
  store.changePeriod(value);
}

// ── 카테고리 파이 차트 데이터 ──
const pieGradient = computed(() => {
  const dist = store.contentStats?.category_distribution;
  if (!dist || dist.length === 0) return "conic-gradient(#94a3b8 0% 100%)";

  const colors = [
    "#3b82f6", "#10b981", "#8b5cf6", "#f59e0b",
    "#ef4444", "#06b6d4", "#ec4899", "#84cc16",
  ];

  let cumulative = 0;
  const stops: string[] = [];
  dist.forEach((item, idx) => {
    const color = colors[idx % colors.length];
    const start = cumulative;
    cumulative += item.ratio;
    stops.push(`${color} ${start}% ${cumulative}%`);
  });

  return `conic-gradient(${stops.join(", ")})`;
});

// ── 변동률 포맷 ──
function formatChange(value: number): string {
  if (value > 0) return `+${value.toFixed(1)}%`;
  if (value < 0) return `${value.toFixed(1)}%`;
  return "0%";
}

function changeColor(value: number): string {
  if (value > 0) return "text-emerald-500";
  if (value < 0) return "text-red-500";
  return "text-slate-400";
}

// ── 숫자 포맷 ──
function formatNumber(value: number): string {
  if (value >= 10000) return `${(value / 10000).toFixed(1)}만`;
  if (value >= 1000) return `${(value / 1000).toFixed(1)}K`;
  return value.toLocaleString();
}

// ── 차트 바 높이 ──
function barHeight(dau: number): string {
  const max = store.maxDau;
  const pct = max > 0 ? (dau / max) * 100 : 0;
  return `${Math.max(pct, 2)}%`;
}

// ── 시스템 상태 뱃지 ──
function statusBadgeClass(status: string): string {
  return status === "up"
    ? "bg-emerald-100 text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-400"
    : "bg-red-100 text-red-700 dark:bg-red-900/30 dark:text-red-400";
}

// ── 카테고리 색상 (분포용) ──
const categoryColors = [
  "#3b82f6", "#10b981", "#8b5cf6", "#f59e0b",
  "#ef4444", "#06b6d4", "#ec4899", "#84cc16",
];
</script>

<template>
  <div class="min-h-screen mesh-bg p-4 md:p-6 lg:p-8">
    <!-- 헤더 -->
    <header class="mb-8">
      <h1 class="text-2xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
        <Icon name="admin_panel_settings" class="text-3xl" />
        관리자 대시보드
      </h1>
      <p class="mt-1 text-sm text-slate-500 dark:text-slate-400">
        플랫폼 통계 및 시스템 상태를 한눈에 확인합니다.
      </p>
    </header>

    <!-- 로딩 -->
    <div
      v-if="store.isLoading && !store.overview"
      class="flex items-center justify-center py-32"
    >
      <div class="text-center">
        <span class="material-symbols-outlined text-5xl animate-spin text-blue-500">
          progress_activity
        </span>
        <p class="mt-4 text-slate-500 dark:text-slate-400">통계 로드 중...</p>
      </div>
    </div>

    <!-- 에러 -->
    <div
      v-else-if="store.error && !store.overview"
      class="glass-card p-6 text-center"
    >
      <span class="material-symbols-outlined text-5xl text-amber-500">warning</span>
      <p class="mt-3 text-slate-700 dark:text-slate-300">{{ store.error }}</p>
      <button
        class="mt-4 px-4 py-2 bg-blue-500 text-white rounded-lg hover:bg-blue-600 transition-colors"
        @click="store.fetchAll()"
      >
        다시 시도
      </button>
    </div>

    <!-- 메인 콘텐츠 -->
    <template v-else-if="store.overview">
      <!-- ============================================================ -->
      <!-- KPI 카드 6개 (2행 × 3열) -->
      <!-- ============================================================ -->
      <section class="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-4 mb-8">
        <div
          v-for="kpi in store.kpiCards"
          :key="kpi.label"
          class="glass-card p-4 flex flex-col"
        >
          <div class="flex items-center gap-2 mb-2">
            <span class="material-symbols-outlined text-lg text-blue-500">
              {{ kpi.icon }}
            </span>
            <span class="text-xs font-medium text-slate-500 dark:text-slate-400">
              {{ kpi.label }}
            </span>
          </div>
          <div class="text-2xl font-bold text-slate-900 dark:text-white">
            {{ formatNumber(kpi.value) }}
          </div>
          <div :class="['text-xs mt-1', changeColor(kpi.change)]">
            {{ formatChange(kpi.change) }}
            <span class="text-slate-400">vs 어제</span>
          </div>
        </div>
      </section>

      <!-- 누적 지표 -->
      <section class="grid grid-cols-2 gap-4 mb-8">
        <div class="glass-card p-4 flex items-center gap-3">
          <span class="material-symbols-outlined text-2xl text-indigo-500">people</span>
          <div>
            <div class="text-xs text-slate-500 dark:text-slate-400">누적 사용자</div>
            <div class="text-xl font-bold text-slate-900 dark:text-white">
              {{ formatNumber(store.overview.cumulative.total_users) }}
            </div>
          </div>
        </div>
        <div class="glass-card p-4 flex items-center gap-3">
          <span class="material-symbols-outlined text-2xl text-teal-500">article</span>
          <div>
            <div class="text-xs text-slate-500 dark:text-slate-400">누적 기사</div>
            <div class="text-xl font-bold text-slate-900 dark:text-white">
              {{ formatNumber(store.overview.cumulative.total_articles) }}
            </div>
          </div>
        </div>
      </section>

      <!-- ============================================================ -->
      <!-- 기간 선택 탭 -->
      <!-- ============================================================ -->
      <div class="flex gap-2 mb-6">
        <button
          v-for="p in periods"
          :key="p.value"
          :class="[
            'px-3 py-1.5 rounded-lg text-sm font-medium transition-colors',
            store.selectedPeriod === p.value
              ? 'bg-blue-500 text-white'
              : 'bg-white/60 dark:bg-slate-800/60 text-slate-600 dark:text-slate-400 hover:bg-white/80 dark:hover:bg-slate-700/60',
          ]"
          @click="selectPeriod(p.value)"
        >
          {{ p.label }}
        </button>
      </div>

      <!-- ============================================================ -->
      <!-- 사용자 추이 차트 -->
      <!-- ============================================================ -->
      <section v-if="store.userStats" class="glass-card p-6 mb-8">
        <h2 class="text-lg font-semibold text-slate-900 dark:text-white mb-1">
          <span class="material-symbols-outlined align-middle mr-1">trending_up</span>
          사용자 추이
        </h2>

        <!-- 요약 -->
        <div class="flex gap-6 text-sm text-slate-500 dark:text-slate-400 mb-4">
          <span>
            평균 DAU:
            <strong class="text-slate-900 dark:text-white">
              {{ store.userStats.summary.avg_dau }}
            </strong>
          </span>
          <span>
            피크 DAU:
            <strong class="text-slate-900 dark:text-white">
              {{ store.userStats.summary.peak_dau }}
            </strong>
          </span>
          <span>
            총 신규:
            <strong class="text-slate-900 dark:text-white">
              {{ store.userStats.summary.total_new_users }}
            </strong>
          </span>
        </div>

        <!-- 바 차트 -->
        <div class="flex items-end gap-1 h-48 border-b border-slate-200 dark:border-slate-700">
          <div
            v-for="day in store.userStats.daily"
            :key="day.date"
            class="flex-1 flex flex-col items-center justify-end h-full"
          >
            <div
              class="w-full max-w-[32px] bg-blue-500/80 rounded-t transition-all duration-300 hover:bg-blue-600"
              :style="{ height: barHeight(day.dau) }"
              :title="`${day.date}: DAU ${day.dau}`"
            />
          </div>
        </div>

        <!-- X축 라벨 (간소화) -->
        <div class="flex gap-1 mt-1">
          <div
            v-for="(day, idx) in store.userStats.daily"
            :key="day.date"
            class="flex-1 text-center text-[10px] text-slate-400"
          >
            <template v-if="idx === 0 || idx === store.userStats.daily.length - 1 || idx % Math.ceil(store.userStats.daily.length / 7) === 0">
              {{ day.date.slice(5) }}
            </template>
          </div>
        </div>
      </section>

      <!-- ============================================================ -->
      <!-- 카테고리 분포 + 인기 기사 -->
      <!-- ============================================================ -->
      <section class="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-8">
        <!-- 카테고리 분포 -->
        <div v-if="store.contentStats" class="glass-card p-6">
          <h2 class="text-lg font-semibold text-slate-900 dark:text-white mb-4">
            <span class="material-symbols-outlined align-middle mr-1">donut_large</span>
            카테고리 분포
          </h2>

          <div class="flex items-center gap-6">
            <!-- 파이 차트 -->
            <div
              class="w-32 h-32 rounded-full flex-shrink-0 flex items-center justify-center"
              :style="{
                background: pieGradient,
              }"
            >
              <div class="w-16 h-16 rounded-full bg-white dark:bg-slate-900" />
            </div>

            <!-- 범례 -->
            <div class="flex flex-col gap-1.5 text-sm">
              <div
                v-for="(item, idx) in store.contentStats.category_distribution"
                :key="item.category"
                class="flex items-center gap-2"
              >
                <span
                  class="w-3 h-3 rounded-sm flex-shrink-0"
                  :style="{ backgroundColor: categoryColors[idx % categoryColors.length] }"
                />
                <span class="text-slate-700 dark:text-slate-300">{{ item.category }}</span>
                <span class="text-slate-400 ml-auto">{{ item.ratio.toFixed(1) }}%</span>
              </div>
            </div>
          </div>
        </div>

        <!-- 인기 기사 Top 10 -->
        <div v-if="store.contentStats" class="glass-card p-6">
          <h2 class="text-lg font-semibold text-slate-900 dark:text-white mb-4">
            <span class="material-symbols-outlined align-middle mr-1">star</span>
            인기 기사 Top 10
          </h2>

          <div
            v-if="store.contentStats.top_articles.length === 0"
            class="text-center text-slate-400 py-8"
          >
            해당 기간에 기사가 없습니다.
          </div>

          <div v-else class="space-y-2 max-h-80 overflow-y-auto">
            <div
              v-for="(article, idx) in store.contentStats.top_articles"
              :key="article.id"
              class="flex items-center gap-3 py-2 border-b border-slate-100 dark:border-slate-800 last:border-0"
            >
              <span class="text-sm font-bold text-slate-400 w-5 text-right">
                {{ idx + 1 }}
              </span>
              <div class="flex-1 min-w-0">
                <div class="text-sm font-medium text-slate-900 dark:text-white truncate">
                  {{ article.title }}
                </div>
                <div class="text-xs text-slate-400">
                  {{ article.category || "미분류" }}
                </div>
              </div>
              <div class="flex items-center gap-3 text-xs text-slate-500 flex-shrink-0">
                <span class="flex items-center gap-0.5">
                  <span class="material-symbols-outlined text-sm">visibility</span>
                  {{ article.view_count }}
                </span>
                <span class="flex items-center gap-0.5">
                  <span class="material-symbols-outlined text-sm">favorite</span>
                  {{ article.like_count }}
                </span>
              </div>
            </div>
          </div>
        </div>
      </section>

      <!-- ============================================================ -->
      <!-- 시스템 상태 -->
      <!-- ============================================================ -->
      <section v-if="store.systemStatus" class="glass-card p-6">
        <h2 class="text-lg font-semibold text-slate-900 dark:text-white mb-4">
          <span class="material-symbols-outlined align-middle mr-1">monitor_heart</span>
          시스템 상태
        </h2>

        <div class="grid grid-cols-2 md:grid-cols-4 gap-4">
          <!-- DB 상태 -->
          <div class="flex items-center gap-3">
            <span class="material-symbols-outlined text-xl text-blue-500">database</span>
            <div>
              <div class="text-xs text-slate-500 dark:text-slate-400">Database</div>
              <div class="flex items-center gap-2">
                <span
                  :class="['px-1.5 py-0.5 rounded text-xs font-medium', statusBadgeClass(store.systemStatus.database.status)]"
                >
                  {{ store.systemStatus.database.status.toUpperCase() }}
                </span>
                <span v-if="store.systemStatus.database.latency_ms !== null" class="text-xs text-slate-400">
                  {{ store.systemStatus.database.latency_ms }}ms
                </span>
              </div>
            </div>
          </div>

          <!-- ES 상태 -->
          <div class="flex items-center gap-3">
            <span class="material-symbols-outlined text-xl text-amber-500">search</span>
            <div>
              <div class="text-xs text-slate-500 dark:text-slate-400">Elasticsearch</div>
              <div class="flex items-center gap-2">
                <span
                  :class="['px-1.5 py-0.5 rounded text-xs font-medium', statusBadgeClass(store.systemStatus.elasticsearch.status)]"
                >
                  {{ store.systemStatus.elasticsearch.status.toUpperCase() }}
                </span>
                <span v-if="store.systemStatus.elasticsearch.latency_ms !== null" class="text-xs text-slate-400">
                  {{ store.systemStatus.elasticsearch.latency_ms }}ms
                </span>
              </div>
            </div>
          </div>

          <!-- 총 사용자 -->
          <div class="flex items-center gap-3">
            <span class="material-symbols-outlined text-xl text-indigo-500">people</span>
            <div>
              <div class="text-xs text-slate-500 dark:text-slate-400">총 사용자</div>
              <div class="text-lg font-bold text-slate-900 dark:text-white">
                {{ formatNumber(store.systemStatus.counts.total_users) }}
              </div>
            </div>
          </div>

          <!-- 총 기사 -->
          <div class="flex items-center gap-3">
            <span class="material-symbols-outlined text-xl text-teal-500">article</span>
            <div>
              <div class="text-xs text-slate-500 dark:text-slate-400">총 기사</div>
              <div class="text-lg font-bold text-slate-900 dark:text-white">
                {{ formatNumber(store.systemStatus.counts.total_articles) }}
              </div>
            </div>
          </div>
        </div>
      </section>

      <!-- ============================================================ -->
      <!-- 뉴스 통계 대시보드 -->
      <!-- ============================================================ -->
      <section class="mt-12 border-t border-slate-200 dark:border-slate-700 pt-8">
        <h2 class="text-xl font-bold text-slate-900 dark:text-white mb-6">
          뉴스 데이터 분석
        </h2>
        <AdminDashboard />
      </section>
    </template>
  </div>
</template>
