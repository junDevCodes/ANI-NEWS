import {
  fetchMarketIndices,
  fetchTrendingStocks as fetchTrendingStocksApi,
} from "@/entities/market/api/marketApi";
import { normalizeExploreArticles } from "@/features/explore/lib/mappers";
import { apiClient } from "@/shared/api/client";
import { logWarn } from "@/shared/lib/logger";
import { getApiErrorMessage } from "@/shared/lib/normalization";
import type {
  ExploreArticle,
  ExploreTab,
  WeatherInfo,
} from "@/entities/explore";
import {
  MarketIndex,
  RelatedStock,
} from "@/entities/market";

import { defineStore } from "pinia";
import { computed, ref } from "vue";
import { batchSummarizeArticles, toggleArticleLike } from "@/entities/article/api/articleApi";

export const EXPLORE_TABS: ExploreTab[] = [
  { id: "recommended", label: "추천" },
  { id: "top", label: "상위" },
  { id: "tech", label: "테크 & 과학", hasDropdown: true },
];

const FALLBACK_ARTICLES: ExploreArticle[] = [
  {
    id: 1,
    title: "AI 기반 시장 분석 리포트 요약",
    summary: "시스템 연결이 복구될 때까지 임시 기사 데이터를 제공합니다.",
    imageUrl: "https://placehold.co/640x360?text=ANI+Article",
    sourceLogoUrl: "https://placehold.co/64x64?text=A",
    publishedAt: "방금 전",
    category: "경제",
    isLiked: false,
    likeCount: 0,
  },
];

const FALLBACK_WEATHER: WeatherInfo = {
  location: "서울, 대한민국",
  temperature: 10,
  condition: "맑음",
  conditionIcon: "sunny",
  high: 12,
  low: 4,
};

const FALLBACK_MARKET_INDICES: MarketIndex[] = [
  {
    symbol: "KOSPI",
    name: "코스피",
    price: 0,
    changePercent: 0,
    currency: "KRW",
    marketStatus: "closed",
  },
];

const FALLBACK_TRENDING_STOCKS: RelatedStock[] = [
  {
    symbol: "N/A",
    name: "데이터 준비 중",
    price: 0,
    changePercent: 0,
    sentiment: "neutral",
  },
];

export const useExploreStore = defineStore("explore", () => {
  const activeTabId = ref<string>("recommended");
  const articles = ref<ExploreArticle[]>([]);
  const weather = ref<WeatherInfo | null>(null);
  const marketIndices = ref<MarketIndex[]>([]);
  const trendingStocks = ref<RelatedStock[]>([]);
  const isLoading = ref(false);
  const error = ref<string | null>(null);

  const heroArticle = computed(() => articles.value[0] ?? null);
  const smallArticles = computed(() => articles.value.slice(1, 4));
  const secondaryArticles = computed(() => articles.value.slice(4));
  const activeTab = computed(
    () =>
      EXPLORE_TABS.find((tab) => tab.id === activeTabId.value) ??
      EXPLORE_TABS[0],
  );

  function setActiveTab(tabId: string): void {
    activeTabId.value = tabId;
    void fetchArticles();
  }

  async function fetchArticles(): Promise<void> {
    isLoading.value = true;
    error.value = null;

    try {
      const response = await apiClient.get("/articles/", {
        params: {
          sort: activeTabId.value === "top" ? "popular" : "latest",
          page_size: 12,
        },
      });
      const normalized = normalizeExploreArticles(response.data);
      articles.value = normalized.length > 0 ? normalized : FALLBACK_ARTICLES;
      if (normalized.length === 0) {
        logWarn("기사 응답이 비어 있어 대체 데이터를 사용합니다.");
      } else {
        // 백그라운드로 AI 요약 미리 생성
        batchSummarizeArticles(normalized.map((a) => a.id));
      }
    } catch (err) {
      error.value = getApiErrorMessage(err);
      articles.value = FALLBACK_ARTICLES;
      logWarn("기사 API 호출이 실패하여 대체 데이터를 사용합니다.", {
        reason: error.value,
      });
    } finally {
      isLoading.value = false;
    }
  }

  async function fetchWeather(): Promise<void> {
    weather.value = FALLBACK_WEATHER;
  }

  async function fetchMarketData(): Promise<void> {
    try {
      const indices = await fetchMarketIndices();
      marketIndices.value =
        indices.length > 0 ? indices : FALLBACK_MARKET_INDICES;
      if (indices.length === 0) {
        logWarn("시장 지수 응답이 비어 있어 대체 데이터를 사용합니다.");
      }
    } catch (err) {
      marketIndices.value = FALLBACK_MARKET_INDICES;
      logWarn("시장 지수 API 호출이 실패하여 대체 데이터를 사용합니다.", {
        reason: getApiErrorMessage(err),
      });
    }
  }

  async function fetchTrendingStocks(): Promise<void> {
    try {
      const stocks = await fetchTrendingStocksApi(10);
      trendingStocks.value =
        stocks.length > 0 ? stocks : FALLBACK_TRENDING_STOCKS;
      if (stocks.length === 0) {
        logWarn("트렌딩 종목 응답이 비어 있어 대체 데이터를 사용합니다.");
      }
    } catch (err) {
      trendingStocks.value = FALLBACK_TRENDING_STOCKS;
      logWarn("트렌딩 종목 API 호출이 실패하여 대체 데이터를 사용합니다.", {
        reason: getApiErrorMessage(err),
      });
    }
  }

  async function initializeExplore(): Promise<void> {
    await Promise.all([
      fetchArticles(),
      fetchWeather(),
      fetchMarketData(),
      fetchTrendingStocks(),
    ]);
  }

  async function toggleLike(articleId: number): Promise<void> {
    const article = articles.value.find((a) => a.id === articleId);
    if (!article) {
      return;
    }
    const currentLiked = article.isLiked;
    article.likeCount += currentLiked ? -1 : 1;

    console.log(article.likeCount)
    
    try {
      if (article) {
        article.isLiked = !article.isLiked;
      }
      await toggleArticleLike(articleId, currentLiked);
    } catch (err) {
      article.isLiked = currentLiked;
      article.likeCount -= currentLiked ? -1 : 1;

      logWarn("좋아요 토글 API 호출이 실패했습니다.", {
        reason: getApiErrorMessage(err),
      });
    }
  }

  return {
    activeTabId,
    articles,
    weather,
    marketIndices,
    trendingStocks,
    isLoading,
    error,
    heroArticle,
    smallArticles,
    secondaryArticles,
    activeTab,
    setActiveTab,
    fetchArticles,
    fetchWeather,
    fetchMarketData,
    fetchTrendingStocks,
    initializeExplore,
    toggleLike,
  };
});
