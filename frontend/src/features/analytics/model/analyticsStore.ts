import {
  fetchAnalyticsOverview,
  type AnalyticsOverview,
  type InterestDistributionItem,
} from "@/entities/analytics";
import { logWarn } from "@/shared/lib/logger";
import { getApiErrorMessage } from "@/shared/lib/normalization";
import { defineStore } from "pinia";
import { computed, ref } from "vue";

function createIsoTimestamp(dayOffset: number, hour: number, minute: number): string {
  const date = new Date();
  date.setDate(date.getDate() - dayOffset);
  date.setHours(hour, minute, 0, 0);
  return date.toISOString();
}

/** API 에러 시 표시할 샘플 데이터 */
const FALLBACK_OVERVIEW: AnalyticsOverview = {
  summary: {
    monthlyArticleCount: 42,
    topCategory: "기술 & 경제",
    totalReadingMinutes: 200,
    readingStreak: 0,
  },
  interestDistribution: [
    { category: "기술", ratio: 30, color: "#5b7be9" },
    { category: "경제", ratio: 20, color: "#78d37f" },
    { category: "사회", ratio: 20, color: "#ea7a74" },
    { category: "연예", ratio: 15, color: "#f0c23f" },
    { category: "기타", ratio: 15, color: "#6a5dd9" },
  ],
  keywordCloud: [
    { keyword: "인공지능", weight: 10, color: "#425fd8" },
    { keyword: "반도체", weight: 11, color: "#d64843" },
    { keyword: "주식", weight: 8, color: "#4ba893" },
    { keyword: "메타버스", weight: 7, color: "#6892df" },
    { keyword: "넷플릭스", weight: 7, color: "#6d74e5" },
    { keyword: "비트코인", weight: 6, color: "#6a7087" },
    { keyword: "스타트업", weight: 5, color: "#8492b4" },
    { keyword: "미래기술", weight: 5, color: "#e59b9d" },
    { keyword: "혁신", weight: 4, color: "#8d96a9" },
  ],
  timeline: [
    {
      id: 1,
      title: '"AI 기술과 변화하는 미래 산업 지형도"',
      category: "기술",
      readDurationMinutes: 5,
      viewedAt: createIsoTimestamp(0, 10, 20),
      thumbnailUrl: null,
    },
    {
      id: 2,
      title: '"최근 비트코인 가격 변동성 분석 및 향후 전망"',
      category: "경제",
      readDurationMinutes: 8,
      viewedAt: createIsoTimestamp(0, 15, 45),
      thumbnailUrl: null,
    },
    {
      id: 3,
      title: '"메타버스와 Web3 트렌드 탐구"',
      category: "사회",
      readDurationMinutes: 12,
      viewedAt: createIsoTimestamp(4, 14, 10),
      thumbnailUrl: null,
    },
  ],
};

function isInterestDistributionValid(
  distribution: InterestDistributionItem[],
): boolean {
  const total = distribution.reduce((sum, item) => sum + Math.max(item.ratio, 0), 0);
  return total > 0;
}

/** API 응답이 실제 데이터를 포함하는지 판별 */
function isOverviewEmpty(payload: AnalyticsOverview): boolean {
  return (
    payload.summary.monthlyArticleCount === 0 &&
    (!payload.timeline || payload.timeline.length === 0) &&
    (!payload.interestDistribution || payload.interestDistribution.length === 0)
  );
}

/** API 응답 검증 및 정규화 (null 안전성 확보) */
function normalizeOverview(
  payload: AnalyticsOverview | null | undefined,
): AnalyticsOverview {
  if (!payload) {
    return FALLBACK_OVERVIEW;
  }

  const summary = payload.summary ?? FALLBACK_OVERVIEW.summary;
  const interestDistribution =
    payload.interestDistribution?.length > 0 &&
    isInterestDistributionValid(payload.interestDistribution)
      ? payload.interestDistribution
      : [];
  const timeline =
    payload.timeline?.length > 0 ? payload.timeline : [];
  const keywordCloud =
    payload.keywordCloud?.length > 0
      ? payload.keywordCloud
      : [];

  return {
    summary: {
      monthlyArticleCount: Math.max(0, Number(summary.monthlyArticleCount) || 0),
      topCategory: summary.topCategory ?? null,
      totalReadingMinutes: Math.max(0, Number(summary.totalReadingMinutes) || 0),
      readingStreak: Math.max(0, Number(summary.readingStreak) || 0),
    },
    interestDistribution,
    timeline,
    keywordCloud,
  };
}

export const useAnalyticsStore = defineStore("analytics", () => {
  const overview = ref<AnalyticsOverview>(FALLBACK_OVERVIEW);
  const isLoading = ref(false);
  const error = ref<string | null>(null);
  /** API 성공했으나 데이터가 없는 상태 (신규 사용자) */
  const isEmpty = ref(false);
  /** API 에러로 샘플 데이터 표시 중 */
  const isFallback = ref(true);

  /** 타임라인 최신순 정렬 (NaN 날짜 안전 처리) */
  const sortedTimeline = computed(() =>
    [...overview.value.timeline].sort((a, b) => {
      const timeA = new Date(a.viewedAt).getTime() || 0;
      const timeB = new Date(b.viewedAt).getTime() || 0;
      return timeB - timeA;
    }),
  );

  const topKeywords = computed(() =>
    [...overview.value.keywordCloud].sort((a, b) => b.weight - a.weight),
  );

  async function fetchOverview(): Promise<void> {
    isLoading.value = true;
    error.value = null;

    try {
      const payload = await fetchAnalyticsOverview();
      const normalized = normalizeOverview(payload);

      if (payload && isOverviewEmpty(payload)) {
        overview.value = normalized;
        isEmpty.value = true;
        isFallback.value = false;
      } else {
        overview.value = normalized;
        isEmpty.value = false;
        isFallback.value = false;
      }
    } catch (err) {
      error.value = getApiErrorMessage(err);
      overview.value = FALLBACK_OVERVIEW;
      isEmpty.value = false;
      isFallback.value = true;
      logWarn(
        "Analytics API 호출에 실패하여 대체 데이터를 사용합니다.",
        { reason: error.value },
      );
    } finally {
      isLoading.value = false;
    }
  }

  return {
    overview,
    isLoading,
    error,
    isEmpty,
    isFallback,
    sortedTimeline,
    topKeywords,
    fetchOverview,
  };
});
