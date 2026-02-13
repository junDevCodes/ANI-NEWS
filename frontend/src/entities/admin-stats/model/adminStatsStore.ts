// ============================================================
// 관리자 통계 Pinia 스토어
// ============================================================

import { ref, computed } from "vue";
import { defineStore } from "pinia";
import {
  fetchAdminOverview,
  fetchAdminUserStats,
  fetchAdminContentStats,
  fetchAdminSystemStatus,
  fetchAdminDashboard,
} from "../api/adminStatsApi";
import type {
  AdminOverview,
  AdminUserStats,
  AdminContentStats,
  AdminSystemStatus,
  AdminDashboardPeriod,
  AdminDashboardData,
  CategoryDistribution,
} from "./types";

// 초기값 / Fallback Mock Data
const defaultDashboardData: AdminDashboardData = {
  report_date: new Date().toISOString().split("T")[0],
  period_type: "daily",
  total_articles: 0,
  analysis_engine: "spark",
  category_counts: {},
  top_keywords: [],
  trend_keywords: [],
  hourly_distribution: {},
  source_counts: {},
};

const nanToEtc = (category_distribution: CategoryDistribution[]) => {
  const nan = category_distribution.find((d) => d.category === "nan")
  if (nan) {
    nan.category = "기타"
  }
};

export const useAdminStatsStore = defineStore("adminStats", () => {
  // ── 상태 ──

  const overview = ref<AdminOverview | null>(null);
  const userStats = ref<AdminUserStats | null>(null);
  const contentStats = ref<AdminContentStats | null>(null);
  const systemStatus = ref<AdminSystemStatus | null>(null);
  const dashboardData = ref<AdminDashboardData>(defaultDashboardData);

  const _loadingCount = ref(0);
  const isLoading = computed(() => _loadingCount.value > 0);

  /** 로딩 카운터 감소 (음수 방어) */
  function _decLoading(): void {
    _loadingCount.value = Math.max(0, _loadingCount.value - 1);
  }
  const error = ref<string | null>(null);

  // 현재 선택된 기간
  const selectedPeriod = ref("7d");
  const selectedDashboardPeriod = ref<AdminDashboardPeriod>("daily");

  // ── 계산된 속성 ──

  /** KPI 카드에 표시할 6개 지표 */
  const kpiCards = computed(() => {
    if (!overview.value) return [];

    const t = overview.value.today;
    const c = overview.value.change_percent;

    return [
      { label: "DAU", value: t.dau, change: c.dau, icon: "group" },
      { label: "신규 가입", value: t.new_users, change: c.new_users, icon: "person_add" },
      { label: "수집 기사", value: t.articles_collected, change: c.articles_collected, icon: "newspaper" },
      { label: "읽기", value: t.total_reads, change: c.total_reads, icon: "visibility" },
      { label: "좋아요", value: t.total_likes, change: c.total_likes, icon: "favorite" },
      { label: "채팅 세션", value: t.total_chat_sessions, change: c.total_chat_sessions, icon: "chat" },
    ];
  });

  /** 사용자 추이 차트의 최대 DAU (Y축 범위) */
  const maxDau = computed(() => {
    if (!userStats.value) return 10;
    const values = userStats.value.daily.map((d) => d.dau);
    return Math.max(...values, 1);
  });

  // ── 액션 ──

  /** 모든 관리자 통계를 병렬 로드 */
  async function fetchAll() {
    _loadingCount.value++;
    error.value = null;

    try {
      const [ov, us, cs, ss] = await Promise.all([
        fetchAdminOverview(),
        fetchAdminUserStats(selectedPeriod.value),
        fetchAdminContentStats(selectedPeriod.value),
        fetchAdminSystemStatus(),
      ]);

      overview.value = ov;
      userStats.value = us;

      // nan -> 기타 변경
      nanToEtc(cs.category_distribution);
      contentStats.value = cs;
      systemStatus.value = ss;
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : "관리자 통계 로드 실패";
      error.value = msg;
    } finally {
      _decLoading();
    }
  }

  /** 기간 변경 시 사용자/콘텐츠 통계만 재로드 */
  async function changePeriod(period: string) {
    selectedPeriod.value = period;
    _loadingCount.value++;

    try {
      const [us, cs] = await Promise.all([
        fetchAdminUserStats(period),
        fetchAdminContentStats(period),
      ]);
      userStats.value = us;

      // nan -> 기타 변경
      nanToEtc(cs.category_distribution);
      contentStats.value = cs;
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : "통계 기간 변경 실패";
      error.value = msg;
    } finally {
      _decLoading();
    }
  }

  /** 대시보드 데이터 로드 */
  async function fetchDashboard(period: AdminDashboardPeriod = selectedDashboardPeriod.value) {
    _loadingCount.value++;
    error.value = null;

    try {
      selectedDashboardPeriod.value = period;
      const data = await fetchAdminDashboard(period);
      dashboardData.value = data;
    } catch (err) {
      error.value = err instanceof Error ? err.message : "데이터 로드 실패";
    } finally {
      _decLoading();
    }
  }

  async function changeDashboardPeriod(period: AdminDashboardPeriod) {
    await fetchDashboard(period);
  }

  return {
    // 상태
    overview,
    userStats,
    contentStats,
    systemStatus,
    dashboardData,
    isLoading,
    error,
    selectedPeriod,
    selectedDashboardPeriod,

    // 계산된 속성
    kpiCards,
    maxDau,

    // 액션
    fetchAll,
    changePeriod,
    fetchDashboard,
    changeDashboardPeriod,
  };
});
