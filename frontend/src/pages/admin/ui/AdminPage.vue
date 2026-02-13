<script setup lang="ts">
/**
 * 관리자 플랫폼 통계 대시보드
 *
 * KPI 카드, 사용자 추이 차트, 카테고리 분포, 인기 기사 Top 10,
 * 시스템 상태, 그리고 뉴스 데이터 분석 리포트를 표시한다.
 */

import { computed, onMounted } from "vue";
import { useRouter } from "vue-router";
import { useAdminStatsStore } from "@/entities/admin-stats";
import Icon from "@/shared/ui/Icon.vue";
import {
  UserTrendsChart,
  CategoryDistributionChart,
  TopArticlesList,
  SystemStatusWidget,
  KpiCardGrid,
  NewsKeywordsChart,
  HourlyActivityChart,
  SourceDistributionChart,
  TotalArticlesCard,
} from "@/features/admin-stats";

// ============================================================
// 스토어 & 데이터
// ============================================================

const router = useRouter();
const store = useAdminStatsStore();

onMounted(() => {
  store.fetchAll();
  store.fetchDashboard("week");
});

// ── 뒤로 가기 ──
function handleBackClick() {
  router.back();
}

// ── 기간 탭 ──
const periods = [
  { label: "1일", value: "1d", dashboardPeriod: "daily" },
  { label: "7일", value: "7d", dashboardPeriod: "week" },
  { label: "30일", value: "30d", dashboardPeriod: "month" },
  { label: "1년", value: "365d", dashboardPeriod: "year" },
] as const;

function selectPeriod(period: (typeof periods)[number]) {
  void Promise.all([
    store.changePeriod(period.value),
    store.changeDashboardPeriod(period.dashboardPeriod),
  ]);
}

// ── 숫자 포맷 ──
function formatNumber(value: number): string {
  if (value >= 10000) return `${(value / 10000).toFixed(1)}만`;
  if (value >= 1000) return `${(value / 1000).toFixed(1)}K`;
  return value.toLocaleString();
}

// Formatting Helpers for Dashboard
const formatDate = (dateStr: string) => {
  if (!dateStr) return "";
  const d = new Date(dateStr);
  return d.toLocaleDateString("ko-KR", {
    year: "numeric",
    month: "long",
    day: "numeric",
    weekday: "long",
  });
};

const reportTitlePrefix = computed(() => {
  if (store.selectedDashboardPeriod === "week") return "주간";
  if (store.selectedDashboardPeriod === "month") return "월간";
  if (store.selectedDashboardPeriod === "year") return "연간";
  return "일간";
});

const dashboardUpdatedText = computed(() => {
  const { period_start: periodStart, period_end: periodEnd, report_date: reportDate } =
    store.dashboardData;

  if (
    store.selectedDashboardPeriod !== "daily" &&
    periodStart &&
    periodEnd
  ) {
    return `${formatDate(periodStart)} ~ ${formatDate(periodEnd)}`;
  }

  return formatDate(reportDate);
});
</script>

<template>
  <div class="p-6 bg-gray-50 min-h-screen font-sans space-y-8">
    <!-- 뒤로 가기 버튼 -->
    <button
      @click="handleBackClick"
      class="flex items-center gap-2 text-slate-600 hover:text-slate-900 transition-colors group mb-4"
    >
      <Icon name="arrow_back" class="text-xl group-hover:-translate-x-1 transition-transform" />
      <span class="text-sm font-medium">뒤로 가기</span>
    </button>

    <!-- 헤더 -->
    <header class="flex flex-col md:flex-row justify-between items-start md:items-center mb-8">
      <div>
        <h1 class="text-3xl font-bold text-gray-900 tracking-tight flex items-center gap-2">
          <Icon name="admin_panel_settings" class="text-3xl text-indigo-600" />
          Platform Overview
        </h1>
        <p class="text-sm text-gray-500 mt-1">
          플랫폼 통계 및 시스템 상태를 한눈에 확인합니다.
        </p>
      </div>

      <!-- 기간 선택 탭 -->
      <div class="flex gap-2 mt-4 md:mt-0 bg-white p-1 rounded-lg border border-gray-100 shadow-sm">
        <button
          v-for="p in periods"
          :key="p.value"
          :class="[
            'px-3 py-1.5 rounded-md text-sm font-medium transition-colors',
            store.selectedPeriod === p.value
              ? 'bg-blue-50 text-blue-600 shadow-sm'
              : 'text-gray-500 hover:text-gray-700 hover:bg-gray-50',
          ]"
          @click="selectPeriod(p)"
        >
          {{ p.label }}
        </button>
      </div>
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
        <p class="mt-4 text-gray-500">통계 로드 중...</p>
      </div>
    </div>

    <!-- 에러 -->
    <div
      v-else-if="store.error && !store.overview"
      class="bg-white rounded-2xl p-6 shadow-sm border border-gray-100 text-center"
    >
      <span class="material-symbols-outlined text-5xl text-amber-500">warning</span>
      <p class="mt-3 text-gray-700">{{ store.error }}</p>
      <button
        class="mt-4 px-4 py-2 bg-blue-500 text-white rounded-lg hover:bg-blue-600 transition-colors"
        @click="store.fetchAll()"
      >
        다시 시도
      </button>
    </div>

    <!-- 메인 콘텐츠 -->
    <template v-else-if="store.overview">
      <!-- 1. KPI Cards Row -->
      <KpiCardGrid :cards="store.kpiCards" />

      <!-- 2. Summary Row (Cumulative Entities & Daily News) -->
      <section class="grid grid-cols-1 md:grid-cols-3 gap-4 mb-8">
        <!-- Platform Total Users -->
        <div class="bg-white rounded-2xl p-6 shadow-sm border border-gray-100 flex items-center gap-4">
          <div class="p-3 bg-indigo-50 rounded-xl">
            <span class="material-symbols-outlined text-2xl text-indigo-600">group</span>
          </div>
          <div>
            <div class="text-sm text-gray-500">누적 사용자</div>
            <div class="text-2xl font-bold text-gray-900">
              {{ formatNumber(store.overview.cumulative.total_users) }}
            </div>
          </div>
        </div>
        
        <!-- Platform Total Articles -->
        <div class="bg-white rounded-2xl p-6 shadow-sm border border-gray-100 flex items-center gap-4">
           <div class="p-3 bg-teal-50 rounded-xl">
            <span class="material-symbols-outlined text-2xl text-teal-600">article</span>
          </div>
          <div>
            <div class="text-sm text-gray-500">누적 기사 (Platform)</div>
            <div class="text-2xl font-bold text-gray-900">
              {{ formatNumber(store.overview.cumulative.total_articles) }}
            </div>
          </div>
        </div>

        <!-- News Data Total Articles (Collected Today) -->
        <TotalArticlesCard :count="store.dashboardData.total_articles" />
      </section>

      <!-- 3. Main Charts Row 1: User Trends (2/3) & Category Distribution (1/3) -->
      <section class="grid grid-cols-1 lg:grid-cols-3 gap-6 mb-8">
        <div class="lg:col-span-2">
          <UserTrendsChart
            v-if="store.userStats"
            :data="store.userStats.daily"
            :summary="store.userStats.summary"
          />
        </div>
        <div>
          <CategoryDistributionChart
            v-if="store.contentStats"
            :data="Array.from({ length: 30 }, (_, i) => ({
              category: `Category ${i + 1}`,
              count: Math.floor(Math.random() * 100) + 10,
              ratio: 0 // Dummy ratio, not used in chart
            }))"
          />
        </div>
      </section>

      <!-- 4. Main Charts Row 2: Top Articles (1/2) & Top Keywords (1/2) -->
      <section class="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-8">
        <TopArticlesList
          v-if="store.contentStats"
          :articles="store.contentStats.top_articles"
        />
        
        <NewsKeywordsChart
          :title="`${reportTitlePrefix} 상위 키워드`"
          colorClass="bg-indigo-500"
          :keywords="store.dashboardData.top_keywords"
        />
      </section>

      <!-- 5. Secondary Charts Row: Trend Keywords, Hourly, Source -->
      <section class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6 mb-8">
        <NewsKeywordsChart
          :title="`${reportTitlePrefix} 추세 키워드`"
          colorClass="bg-purple-500"
          :keywords="store.dashboardData.trend_keywords"
        />

        <HourlyActivityChart :data="store.dashboardData.hourly_distribution" />

        <SourceDistributionChart :data="store.dashboardData.source_counts" />
      </section>

      <!-- 6. Footer: System Status -->
      <SystemStatusWidget
        v-if="store.systemStatus"
        :status="store.systemStatus"
      />
      
      <!-- Last Updated Info Footer -->
      <div class="text-center text-xs text-gray-400 pb-8">
        {{ reportTitlePrefix }} 리포트 기준: {{ dashboardUpdatedText }}
      </div>
    </template>
  </div>
</template>

<style scoped>
.chart {
  height: 100%;
  width: 100%;
}

.custom-scrollbar::-webkit-scrollbar {
  width: 4px;
}
.custom-scrollbar::-webkit-scrollbar-track {
  background: transparent;
}
.custom-scrollbar::-webkit-scrollbar-thumb {
  background-color: #e2e8f0;
  border-radius: 20px;
}
</style>
