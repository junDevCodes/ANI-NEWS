import {
  batchSummarizeArticles,
  fetchExploreFeed,
  toggleArticleLike,
} from "@/entities/article/api/articleApi";
import { fetchCryptoPrices } from "@/entities/explore/api/cryptoApi";
import { fetchExchangeRates } from "@/entities/explore/api/exchangeRateApi";
import { fetchWeatherData } from "@/entities/explore/api/weatherApi";
import type {
  CryptoPrice,
  ExchangeRate,
  ExploreArticle,
  ExploreTab,
  WeatherInfo,
} from "@/entities/explore";
import { normalizeExploreArticles } from "@/features/explore/lib/mappers";
import { apiClient } from "@/shared/api/client";
import { logWarn } from "@/shared/lib/logger";
import { getApiErrorMessage } from "@/shared/lib/normalization";
import { defineStore } from "pinia";
import { computed, ref } from "vue";

type ExploreTabId = "recommended" | "top" | "tech";

interface TimedCache<T> {
  value: T;
  fetchedAt: number;
}

interface FetchOptions {
  force?: boolean;
}

export const EXPLORE_TABS: ExploreTab[] = [
  { id: "recommended", label: "추천" },
  { id: "top", label: "인기" },
  { id: "tech", label: "테크 & 과학", hasDropdown: true },
];

const FALLBACK_ARTICLES: ExploreArticle[] = [
  {
    id: 1,
    title: "AI 기반 시장 분석 리포트 요약",
    summary: "서비스 연결이 복구될 때까지 임시 기사 데이터를 제공합니다.",
    imageUrl: "https://placehold.co/640x360?text=ANI+Article",
    sourceLogoUrl: "https://placehold.co/64x64?text=A",
    publishedAt: "방금 전",
    category: undefined,
    isLiked: false,
    likeCount: 0,
  },
];

const FALLBACK_WEATHER: WeatherInfo = {
  location: "서울",
  temperature: 10,
  condition: "맑음",
  conditionIcon: "sunny",
  high: 12,
  low: 4,
};

const FALLBACK_EXCHANGE_RATES: ExchangeRate[] = [
  {
    currency: "KRW",
    name: "원",
    flag: "????",
    rate: 1450,
    changePercent: 0,
    baseCurrency: "USD",
    updatedAt: "-",
  },
];

const FALLBACK_CRYPTO: CryptoPrice[] = [
  {
    symbol: "BTC",
    name: "비트코인",
    priceKrw: 97_000_000,
    priceUsd: 67_000,
    changePercent: 0,
    icon: "currency_bitcoin",
  },
];

const ARTICLE_CACHE_TTL_MS = 60 * 1000;
const WEATHER_CACHE_TTL_MS = 5 * 60 * 1000;
const EXCHANGE_RATE_CACHE_TTL_MS = 3 * 60 * 1000;
const CRYPTO_CACHE_TTL_MS = 2 * 60 * 1000;

function isFresh(fetchedAt: number, ttlMs: number): boolean {
  return Date.now() - fetchedAt < ttlMs;
}

function toExploreTabId(tabId: string): ExploreTabId {
  if (tabId === "top" || tabId === "tech") {
    return tabId;
  }
  return "recommended";
}

export const useExploreStore = defineStore("explore", () => {
  const activeTabId = ref<string>("recommended");
  const articles = ref<ExploreArticle[]>([]);
  const weather = ref<WeatherInfo | null>(null);
  const exchangeRates = ref<ExchangeRate[]>([]);
  const cryptoPrices = ref<CryptoPrice[]>([]);
  const isLoading = ref(false);
  const error = ref<string | null>(null);

  const articleCache = ref<Partial<Record<ExploreTabId, TimedCache<ExploreArticle[]>>>>({});
  const weatherCache = ref<TimedCache<WeatherInfo> | null>(null);
  const exchangeRateCache = ref<TimedCache<ExchangeRate[]> | null>(null);
  const cryptoCache = ref<TimedCache<CryptoPrice[]> | null>(null);

  const articleRequestToken = ref(0);

  let initializeInFlight: Promise<void> | null = null;
  const articleInFlightByTab = new Map<ExploreTabId, Promise<void>>();
  let weatherInFlight: Promise<void> | null = null;
  let exchangeRateInFlight: Promise<void> | null = null;
  let cryptoInFlight: Promise<void> | null = null;

  const heroArticle = computed(() => articles.value[0] ?? null);
  const smallArticles = computed(() => articles.value.slice(1, 4));
  const secondaryArticles = computed(() => articles.value.slice(4));
  const activeTab = computed(
    () =>
      EXPLORE_TABS.find((tab) => tab.id === activeTabId.value) ??
      EXPLORE_TABS[0],
  );

  function setActiveTab(tabId: string): void {
    if (activeTabId.value === tabId) {
      return;
    }
    activeTabId.value = tabId;
    void fetchArticles();
  }

  async function fetchArticles(options: FetchOptions = {}): Promise<void> {
    const force = options.force ?? false;
    const tab = toExploreTabId(activeTabId.value);
    const cached = articleCache.value[tab];

    if (!force && cached && isFresh(cached.fetchedAt, ARTICLE_CACHE_TTL_MS)) {
      articles.value = cached.value;
      isLoading.value = false;
      return;
    }

    const inFlight = articleInFlightByTab.get(tab);
    if (inFlight) {
      return inFlight;
    }

    const shouldShowLoading = articles.value.length === 0;
    if (shouldShowLoading) {
      isLoading.value = true;
    }
    error.value = null;

    const requestToken = ++articleRequestToken.value;

    const task = (async () => {
      let nextArticles: ExploreArticle[] = FALLBACK_ARTICLES;

      try {
        const response = await fetchExploreFeed({ tab, page_size: 12 });
        const normalized = normalizeExploreArticles(response);
        if (normalized.length > 0) {
          nextArticles = normalized;
          batchSummarizeArticles(normalized.map((article) => article.id));
        } else {
          throw new Error("explore-empty");
        }
      } catch {
        try {
          const fallbackResponse = await apiClient.get("/articles/", {
            params: {
              sort: tab === "top" ? "popular" : "latest",
              page_size: 12,
            },
          });
          const normalized = normalizeExploreArticles(fallbackResponse.data);
          nextArticles = normalized.length > 0 ? normalized : FALLBACK_ARTICLES;
          if (normalized.length > 0) {
            batchSummarizeArticles(normalized.map((article) => article.id));
          }
          if (normalized.length === 0) {
            logWarn("기사 목록 API가 빈 응답을 반환하여 대체 데이터를 사용합니다.");
          }
        } catch (fallbackErr) {
          error.value = getApiErrorMessage(fallbackErr);
          nextArticles = FALLBACK_ARTICLES;
          logWarn("기사 API 호출이 모두 실패하여 대체 데이터를 사용합니다.", {
            reason: error.value,
          });
        }
      }

      articleCache.value[tab] = {
        value: nextArticles,
        fetchedAt: Date.now(),
      };

      if (activeTabId.value === tab && requestToken === articleRequestToken.value) {
        articles.value = nextArticles;
      }
    })().finally(() => {
      articleInFlightByTab.delete(tab);
      if (
        shouldShowLoading &&
        activeTabId.value === tab &&
        requestToken === articleRequestToken.value
      ) {
        isLoading.value = false;
      }
    });

    articleInFlightByTab.set(tab, task);
    return task;
  }

  async function fetchWeather(options: FetchOptions = {}): Promise<void> {
    const force = options.force ?? false;
    if (!force && weatherCache.value && isFresh(weatherCache.value.fetchedAt, WEATHER_CACHE_TTL_MS)) {
      weather.value = weatherCache.value.value;
      return;
    }

    if (weatherInFlight) {
      return weatherInFlight;
    }

    weatherInFlight = (async () => {
      try {
        const nextWeather = await fetchWeatherData();
        weather.value = nextWeather;
        weatherCache.value = {
          value: nextWeather,
          fetchedAt: Date.now(),
        };
      } catch (err) {
        weather.value = FALLBACK_WEATHER;
        weatherCache.value = {
          value: FALLBACK_WEATHER,
          fetchedAt: Date.now(),
        };
        logWarn("날씨 API 호출이 실패하여 기본 데이터를 사용합니다.", {
          reason: err instanceof Error ? err.message : String(err),
        });
      }
    })().finally(() => {
      weatherInFlight = null;
    });

    return weatherInFlight;
  }

  async function fetchExchangeRateData(options: FetchOptions = {}): Promise<void> {
    const force = options.force ?? false;
    if (
      !force &&
      exchangeRateCache.value &&
      isFresh(exchangeRateCache.value.fetchedAt, EXCHANGE_RATE_CACHE_TTL_MS)
    ) {
      exchangeRates.value = exchangeRateCache.value.value;
      return;
    }

    if (exchangeRateInFlight) {
      return exchangeRateInFlight;
    }

    exchangeRateInFlight = (async () => {
      try {
        const rates = await fetchExchangeRates();
        const nextRates = rates.length > 0 ? rates : FALLBACK_EXCHANGE_RATES;
        exchangeRates.value = nextRates;
        exchangeRateCache.value = {
          value: nextRates,
          fetchedAt: Date.now(),
        };

        if (rates.length === 0) {
          logWarn("환율 응답이 비어 있어 대체 데이터를 사용합니다.");
        }
      } catch (err) {
        exchangeRates.value = FALLBACK_EXCHANGE_RATES;
        exchangeRateCache.value = {
          value: FALLBACK_EXCHANGE_RATES,
          fetchedAt: Date.now(),
        };
        logWarn("환율 API 호출이 실패하여 대체 데이터를 사용합니다.", {
          reason: err instanceof Error ? err.message : String(err),
        });
      }
    })().finally(() => {
      exchangeRateInFlight = null;
    });

    return exchangeRateInFlight;
  }

  async function fetchCryptoData(options: FetchOptions = {}): Promise<void> {
    const force = options.force ?? false;
    if (!force && cryptoCache.value && isFresh(cryptoCache.value.fetchedAt, CRYPTO_CACHE_TTL_MS)) {
      cryptoPrices.value = cryptoCache.value.value;
      return;
    }

    if (cryptoInFlight) {
      return cryptoInFlight;
    }

    cryptoInFlight = (async () => {
      try {
        const prices = await fetchCryptoPrices();
        const nextPrices = prices.length > 0 ? prices : FALLBACK_CRYPTO;
        cryptoPrices.value = nextPrices;
        cryptoCache.value = {
          value: nextPrices,
          fetchedAt: Date.now(),
        };

        if (prices.length === 0) {
          logWarn("암호화폐 응답이 비어 있어 대체 데이터를 사용합니다.");
        }
      } catch (err) {
        cryptoPrices.value = FALLBACK_CRYPTO;
        cryptoCache.value = {
          value: FALLBACK_CRYPTO,
          fetchedAt: Date.now(),
        };
        logWarn("암호화폐 API 호출이 실패하여 대체 데이터를 사용합니다.", {
          reason: err instanceof Error ? err.message : String(err),
        });
      }
    })().finally(() => {
      cryptoInFlight = null;
    });

    return cryptoInFlight;
  }

  async function initializeExplore(): Promise<void> {
    if (initializeInFlight) {
      return initializeInFlight;
    }

    initializeInFlight = Promise.all([
      fetchArticles(),
      fetchWeather(),
      fetchExchangeRateData(),
      fetchCryptoData(),
    ])
      .then(() => undefined)
      .finally(() => {
        initializeInFlight = null;
      });

    return initializeInFlight;
  }

  if (typeof window !== "undefined") {
    window.addEventListener("auth:state-changed", () => {
      void fetchArticles({ force: true });
    });
  }

  async function toggleLike(articleId: number): Promise<void> {
    const article = articles.value.find((a) => a.id === articleId);
    if (!article) {
      return;
    }

    const prevLiked = article.isLiked;
    const prevCount = article.likeCount;
    article.isLiked = !prevLiked;
    article.likeCount += prevLiked ? -1 : 1;

    try {
      await toggleArticleLike(articleId, prevLiked);
    } catch (err) {
      article.isLiked = prevLiked;
      article.likeCount = prevCount;

      logWarn("좋아요 토글 API 호출이 실패했습니다.", {
        reason: getApiErrorMessage(err),
      });
    }
  }

  return {
    activeTabId,
    articles,
    weather,
    exchangeRates,
    cryptoPrices,
    isLoading,
    error,
    heroArticle,
    smallArticles,
    secondaryArticles,
    activeTab,
    setActiveTab,
    fetchArticles,
    fetchWeather,
    fetchExchangeRateData,
    fetchCryptoData,
    initializeExplore,
    toggleLike,
  };
});

