<script setup lang="ts">
import type { InterestDistributionItem, KeywordCloudItem } from "@/entities/analytics";
import { useAnalyticsStore } from "@/features/analytics";
import { logInfo } from "@/shared/lib/logger";
import { Icon, TheHeader, TheSideNav } from "@/shared/ui";
import { computed, onMounted, ref } from "vue";
import { useRouter } from "vue-router";

interface DistributionSegment extends InterestDistributionItem {
  percentage: number;
}

const analyticsStore = useAnalyticsStore();
const router = useRouter();

/** 타임라인 전체 보기 토글 */
const showAllTimeline = ref(false);

const timelinePlaceholderGradients = [
  "from-amber-100 to-amber-300",
  "from-slate-800 to-slate-950",
  "from-cyan-100 to-cyan-300",
  "from-indigo-100 to-indigo-300",
];

const keywordPalette = [
  "#4d63de",
  "#d04747",
  "#4ea791",
  "#6a77df",
  "#7f8ba6",
  "#ec9f9f",
];

onMounted(() => {
  void analyticsStore.fetchOverview();
});

const summaryCards = computed(() => {
  const summary = analyticsStore.overview.summary;

  return [
    {
      id: "monthly-articles",
      label: "이번 달 찾은 기사 수",
      value: `${summary.monthlyArticleCount}개`,
      icon: "description",
      gradient: "from-amber-400 via-amber-500 to-amber-600",
    },
    {
      id: "top-category",
      label: "가장 많이 본 분야",
      value: summary.topCategory ?? "아직 없음",
      icon: "monitoring",
      gradient: "from-teal-400 via-emerald-500 to-emerald-600",
    },
    {
      id: "reading-time",
      label: "총 접속 시간",
      value: formatReadingTime(summary.totalReadingMinutes),
      icon: "schedule",
      gradient: "from-indigo-500 via-violet-500 to-blue-600",
    },
    {
      id: "reading-streak",
      label: "연속 방문",
      value: summary.readingStreak > 0 ? `${summary.readingStreak}일` : "시작 전",
      icon: "local_fire_department",
      gradient: "from-orange-400 via-red-500 to-rose-600",
    },
  ];
});

const interestDistribution = computed<DistributionSegment[]>(() => {
  const items = analyticsStore.overview.interestDistribution;
  const total = items.reduce((sum, item) => sum + Math.max(item.ratio, 0), 0);

  if (total <= 0) {
    return [];
  }

  return items.map((item) => ({
    ...item,
    percentage: (Math.max(item.ratio, 0) / total) * 100,
  }));
});

const pieChartStyle = computed(() => {
  if (interestDistribution.value.length === 0) {
    return { background: "#cbd5e1" };
  }

  let start = 0;
  const ranges = interestDistribution.value.map((item) => {
    const end = start + item.percentage;
    const range = `${item.color} ${start.toFixed(2)}% ${end.toFixed(2)}%`;
    start = end;
    return range;
  });

  return {
    background: `conic-gradient(${ranges.join(", ")})`,
  };
});

const timelineItems = computed(() =>
  showAllTimeline.value
    ? analyticsStore.sortedTimeline
    : analyticsStore.sortedTimeline.slice(0, 6),
);

/** 타임라인에 6개 초과 데이터가 있는지 */
const hasMoreTimeline = computed(() => analyticsStore.sortedTimeline.length > 6);

function handleNotificationClick(): void {
  logInfo("통계 페이지 알림 확인 요청");
}

function handleRefresh(): void {
  void analyticsStore.fetchOverview();
}

function handleTimelineToggle(): void {
  showAllTimeline.value = !showAllTimeline.value;
}

function handleTimelineArticleClick(articleId: number): void {
  router.push(`/news/${articleId}`);
}

function formatReadingTime(totalMinutes: number): string {
  if (totalMinutes < 60) {
    return `${totalMinutes}분`;
  }

  const hours = Math.floor(totalMinutes / 60);
  const minutes = totalMinutes % 60;
  return minutes > 0 ? `${hours}시간 ${minutes}분` : `${hours}시간`;
}

function formatTimelineDate(viewedAt: string): string {
  const date = new Date(viewedAt);
  if (Number.isNaN(date.getTime())) {
    return "기록 시간 없음";
  }

  const now = new Date();
  const isToday =
    now.getFullYear() === date.getFullYear() &&
    now.getMonth() === date.getMonth() &&
    now.getDate() === date.getDate();

  const dayLabel = isToday
    ? "오늘"
    : `${date.getMonth() + 1}월 ${date.getDate()}일`;
  const timeLabel = date.toLocaleTimeString("ko-KR", {
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });

  return `${dayLabel} ${timeLabel}`;
}

function keywordStyle(item: KeywordCloudItem, index: number): Record<string, string> {
  const clampedWeight = Math.max(3, Math.min(item.weight, 12));
  const fontSize = 14 + clampedWeight * 2.6;
  const opacity = 0.7 + clampedWeight * 0.02;
  const color = item.color ?? keywordPalette[index % keywordPalette.length];

  return {
    color,
    fontSize: `${fontSize}px`,
    opacity: `${Math.min(opacity, 1)}`,
    fontWeight: clampedWeight >= 9 ? "700" : clampedWeight >= 6 ? "600" : "500",
    lineHeight: "1.1",
  };
}

function categoryBadgeClass(category: string): string {
  if (category.includes("기술")) {
    return "bg-blue-100 text-blue-700 dark:bg-blue-500/20 dark:text-blue-200";
  }
  if (category.includes("경제")) {
    return "bg-emerald-100 text-emerald-700 dark:bg-emerald-500/20 dark:text-emerald-200";
  }
  if (category.includes("사회")) {
    return "bg-violet-100 text-violet-700 dark:bg-violet-500/20 dark:text-violet-200";
  }
  return "bg-slate-100 text-slate-700 dark:bg-slate-500/20 dark:text-slate-200";
}
</script>

<template>
  <div
    class="mesh-bg font-sans text-slate-900 dark:text-slate-100 h-screen flex flex-col transition-colors duration-150 overflow-y-hidden"
  >
    <TheHeader @notification-click="handleNotificationClick" />

    <main class="flex-1 overflow-y-auto">
      <div class="max-w-[1240px] mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <h2 class="text-3xl font-black tracking-tight text-slate-900 dark:text-white">
            나의 뉴스 인사이트
          </h2>
          <button
            type="button"
            class="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 text-sm font-medium text-slate-600 dark:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors disabled:opacity-50"
            :disabled="analyticsStore.isLoading"
            @click="handleRefresh"
          >
            새로고침
          </button>
        </div>

        <!-- 로딩 상태 -->
        <div
          v-if="analyticsStore.isLoading"
          class="flex items-center justify-center py-20"
        >
          <div class="flex flex-col items-center gap-3 text-slate-400 dark:text-slate-500">
            <Icon name="progress_activity" class="text-4xl animate-spin" />
            <p class="text-sm font-medium">통계를 불러오는 중...</p>
          </div>
        </div>

        <!-- API 에러 → 샘플 데이터 안내 배너 -->
        <div
          v-else-if="analyticsStore.error"
          class="rounded-xl border border-amber-200 bg-amber-50 text-amber-800 dark:border-amber-500/30 dark:bg-amber-500/10 dark:text-amber-200 px-4 py-3 text-sm flex items-center gap-2"
        >
          <Icon name="warning" class="text-base" />
          API 연결에 실패해 샘플 통계를 표시 중입니다. ({{ analyticsStore.error }})
        </div>

        <!-- 빈 데이터 안내 배너 (신규 사용자) — 통계 본문과 함께 표시 -->
        <div
          v-if="!analyticsStore.isLoading && analyticsStore.isEmpty"
          class="rounded-xl border border-indigo-200 bg-indigo-50 text-indigo-800 dark:border-indigo-500/30 dark:bg-indigo-500/10 dark:text-indigo-200 px-5 py-4 text-sm flex items-center gap-3"
        >
          <Icon name="auto_stories" class="text-2xl shrink-0" />
          <div>
            <p class="font-bold">아직 읽은 기사가 없어요</p>
            <p class="mt-0.5 opacity-80">기사를 읽으면 나만의 뉴스 인사이트가 여기에 표시됩니다.</p>
          </div>
        </div>

        <!-- 통계 본문 (로딩이 아닐 때, 데이터가 있을 때 표시) -->
        <template v-if="!analyticsStore.isLoading && !analyticsStore.isEmpty">
        <div class="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-4">
          <article
            v-for="card in summaryCards"
            :key="card.id"
            :class="[
              'relative overflow-hidden rounded-2xl px-5 py-4 text-white shadow-md',
              'bg-gradient-to-br',
              card.gradient,
            ]"
          >
            <p class="text-xs font-medium text-white/80">{{ card.label }}</p>
            <p class="mt-1 text-4xl font-black tracking-tight">{{ card.value }}</p>
            <Icon
              :name="card.icon"
              class="absolute right-4 bottom-3 text-6xl text-white/20"
            />
          </article>
        </div>

        <div class="grid grid-cols-1 xl:grid-cols-2 gap-4">
          <section class="glass-card rounded-2xl p-6">
            <h3 class="text-xl font-bold text-slate-900 dark:text-white">
              나의 관심사 분포
            </h3>
            <!-- 관심사 데이터 있을 때 -->
            <div v-if="interestDistribution.length > 0" class="mt-5 flex flex-col sm:flex-row items-center gap-8">
              <div class="relative w-44 h-44 rounded-full shrink-0" :style="pieChartStyle">
                <div
                  class="absolute inset-[23%] rounded-full bg-white dark:bg-slate-900 border border-slate-200/70 dark:border-slate-700/70"
                />
              </div>

              <ul class="w-full space-y-3">
                <li
                  v-for="item in interestDistribution"
                  :key="item.category"
                  class="flex items-center justify-between text-sm"
                >
                  <div class="flex items-center gap-2">
                    <span
                      class="inline-block w-2.5 h-2.5 rounded-full"
                      :style="{ backgroundColor: item.color }"
                    />
                    <span class="text-slate-700 dark:text-slate-200">{{ item.category }}</span>
                  </div>
                  <span class="font-semibold text-slate-600 dark:text-slate-300">
                    {{ Math.round(item.percentage) }}%
                  </span>
                </li>
              </ul>
            </div>
            <!-- 관심사 데이터 없을 때 -->
            <div v-else class="mt-5 flex items-center justify-center min-h-[180px] text-slate-400 dark:text-slate-500 text-sm">
              관심사 데이터가 아직 없습니다.
            </div>
          </section>

          <section class="glass-card rounded-2xl p-6">
            <h3 class="text-xl font-bold text-slate-900 dark:text-white">
              나의 주요 키워드
            </h3>
            <div
              class="mt-5 min-h-[220px] rounded-xl bg-slate-50/70 dark:bg-slate-900/60 border border-slate-200/70 dark:border-slate-800/70 px-4 py-6 flex flex-wrap items-center justify-center gap-x-5 gap-y-4 text-center"
            >
              <!-- 키워드 데이터 있을 때 -->
              <template v-if="analyticsStore.topKeywords.length > 0">
                <span
                  v-for="(keyword, index) in analyticsStore.topKeywords"
                  :key="keyword.keyword"
                  class="inline-block transition-transform duration-150 hover:scale-110"
                  :style="keywordStyle(keyword, index)"
                >
                  {{ keyword.keyword }}
                </span>
              </template>
              <!-- 키워드 데이터 없을 때 -->
              <p v-else class="text-slate-400 dark:text-slate-500 text-sm">
                키워드 데이터가 아직 없습니다.
              </p>
            </div>
          </section>
        </div>

        <section class="glass-card rounded-2xl overflow-hidden">
          <div
            class="px-6 py-4 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between"
          >
            <h3 class="text-xl font-bold text-slate-900 dark:text-white">나의 뉴스 타임라인</h3>
            <button
              v-if="hasMoreTimeline"
              type="button"
              class="text-sm text-indigo-500 hover:text-indigo-600 dark:hover:text-indigo-300 transition-colors"
              @click="handleTimelineToggle"
            >
              {{ showAllTimeline ? '접기' : '전체 보기' }}
            </button>
          </div>

          <!-- 타임라인 데이터 있을 때 -->
          <ul v-if="timelineItems.length > 0">
            <li
              v-for="(item, index) in timelineItems"
              :key="item.id"
              class="px-6 py-5 flex items-center gap-4 border-b border-slate-100 dark:border-slate-800/70 last:border-b-0 cursor-pointer hover:bg-slate-50 dark:hover:bg-slate-800/50 transition-colors"
              @click="handleTimelineArticleClick(item.id)"
            >
              <div
                class="hidden sm:flex w-24 text-xs text-slate-500 dark:text-slate-400 shrink-0"
              >
                {{ formatTimelineDate(item.viewedAt) }}
              </div>

              <div class="min-w-0 flex-1">
                <p class="text-base font-semibold text-slate-900 dark:text-slate-100 truncate">
                  {{ item.title }}
                </p>
                <div class="mt-2 flex items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
                  <span class="px-2 py-0.5 rounded-full font-medium" :class="categoryBadgeClass(item.category)">
                    {{ item.category }}
                  </span>
                  <span>• 읽는 시간 {{ item.readDurationMinutes }}분</span>
                </div>
                <p class="mt-1 text-xs text-slate-400 dark:text-slate-500 sm:hidden">
                  {{ formatTimelineDate(item.viewedAt) }}
                </p>
              </div>

              <div
                class="w-24 h-16 rounded-xl overflow-hidden border border-slate-200 dark:border-slate-700 shrink-0"
              >
                <img
                  v-if="item.thumbnailUrl"
                  :src="item.thumbnailUrl"
                  :alt="item.title"
                  class="w-full h-full object-cover"
                />
                <div
                  v-else
                  :class="[
                    'w-full h-full flex items-center justify-center bg-gradient-to-br',
                    timelinePlaceholderGradients[index % timelinePlaceholderGradients.length],
                  ]"
                >
                  <Icon name="article" class="text-white/80" />
                </div>
              </div>
            </li>
          </ul>
          <!-- 타임라인 데이터 없을 때 -->
          <div v-else class="px-6 py-10 text-center text-slate-400 dark:text-slate-500 text-sm">
            타임라인 데이터가 아직 없습니다.
          </div>
        </section>
        </template>

        <p class="pt-4 text-center text-xs text-slate-400 dark:text-slate-500">
          © 2026 ANI 사용자 통계. All rights reserved.
        </p>
      </div>
    </main>

    <TheSideNav active-id="analytics" />
  </div>
</template>
