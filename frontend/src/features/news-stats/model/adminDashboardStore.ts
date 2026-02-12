/**
 * 관리자 대시보드 Pinia 스토어
 */

import { defineStore } from "pinia";
import { ref } from "vue";
import type { AdminDashboardData } from "./types";
// import { fetchAdminDashboard } from "@/features/news-stats/api/adminDashboardApi";

// 초기값 / Fallback Mock Data
const defaultDashboardData: AdminDashboardData = {
  report_date: new Date().toISOString().split("T")[0],
  total_articles: 0,
  analysis_engine: "spark",
  category_counts: {},
  top_keywords: [],
  trend_keywords: [],
  hourly_distribution: {},
  source_counts: {},
};

const mockDashboardData: AdminDashboardData = {
  "report_date": "2025-10-10",
  "total_articles": 100,
  "analysis_engine": "spark",
  "category_counts": {
    "politics": 58,
    "economy": 21,
    "society": 10,
    "lifestyle": 5,
    "IT_science": 3,
    "industry": 3
  },
  "top_keywords": [
    {
      "keyword": "노벨평화상",
      "count": 17
    },
    {
      "keyword": "마차도",
      "count": 14
    },
    {
      "keyword": "베네수엘라",
      "count": 9
    },
    {
      "keyword": "순매수",
      "count": 7
    },
    {
      "keyword": "외국인",
      "count": 7
    },
    {
      "keyword": "트럼프",
      "count": 7
    },
    {
      "keyword": "거래소",
      "count": 6
    },
    {
      "keyword": "기관",
      "count": 6
    },
    {
      "keyword": "지도자",
      "count": 6
    },
    {
      "keyword": "코스닥",
      "count": 6
    }
  ],
  "trend_keywords": [
    {
      "keyword": "노벨평화상",
      "count": 17
    },
    {
      "keyword": "마차도",
      "count": 14
    },
    {
      "keyword": "베네수엘라",
      "count": 9
    },
    {
      "keyword": "순매수",
      "count": 7
    },
    {
      "keyword": "외국인",
      "count": 7
    },
    {
      "keyword": "트럼프",
      "count": 7
    },
    {
      "keyword": "거래소",
      "count": 6
    },
    {
      "keyword": "기관",
      "count": 6
    },
    {
      "keyword": "지도자",
      "count": 6
    },
    {
      "keyword": "코스닥",
      "count": 6
    }
  ],
  "hourly_distribution": {
    "17": 2,
    "18": 45,
    "19": 17,
    "20": 18,
    "21": 7,
    "22": 2,
    "23": 9
  },
  "source_counts": {
    "한국경제TV": 100
  }
};

export const useAdminDashboardStore = defineStore("adminDashboard", () => {
  // ============================================
  // 상태
  // ============================================

  const dashboardData = ref<AdminDashboardData>(defaultDashboardData);
  const isLoading = ref(false);
  const error = ref<string | null>(null);

  // ============================================
  // 액션
  // ============================================

  async function fetchDashboard() {
    isLoading.value = true;
    error.value = null;

    try {
      // API 호출 (현재 구조상 mock 리턴 가정하거나, 실제 API가 있다면 사용)
      // const data = await fetchAdminDashboard();
      // dashboardData.value = data;

      // 임시로 Mock 데이터 사용 (API 연동 전)
      await new Promise((resolve) => setTimeout(resolve, 500));
      dashboardData.value = mockDashboardData;
    } catch (err) {
      error.value = err instanceof Error ? err.message : "데이터 로드 실패";
      console.error(err);
    } finally {
      isLoading.value = false;
    }
  }

  return {
    dashboardData,
    isLoading,
    error,
    fetchDashboard,
  };
});
