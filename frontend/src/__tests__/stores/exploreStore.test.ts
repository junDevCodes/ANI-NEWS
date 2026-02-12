import { useExploreStore } from "@/features/explore/model/exploreStore";
import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  fetchExploreFeed: vi.fn(),
  toggleArticleLike: vi.fn(),
  fetchWeatherData: vi.fn(),
  fetchExchangeRates: vi.fn(),
  fetchCryptoPrices: vi.fn(),
  apiGet: vi.fn(),
}));

vi.mock("@/entities/article/api/articleApi", () => ({
  fetchExploreFeed: mocks.fetchExploreFeed,
  toggleArticleLike: mocks.toggleArticleLike,
  batchSummarizeArticles: vi.fn(),
}));

vi.mock("@/entities/explore/api/weatherApi", () => ({
  fetchWeatherData: mocks.fetchWeatherData,
}));

vi.mock("@/entities/explore/api/exchangeRateApi", () => ({
  fetchExchangeRates: mocks.fetchExchangeRates,
}));

vi.mock("@/entities/explore/api/cryptoApi", () => ({
  fetchCryptoPrices: mocks.fetchCryptoPrices,
}));

vi.mock("@/shared/api/client", () => ({
  apiClient: {
    get: mocks.apiGet,
  },
}));

function createExplorePayload(articleId: number, title: string) {
  return {
    data: [
      {
        id: articleId,
        attributes: {
          title,
          summary: "요약",
          image_url: "https://example.com/image.jpg",
          write_date: "2026-02-12T10:00:00+09:00",
          is_liked: false,
          like_count: 3,
        },
        relationships: {
          source: {
            logo_url: "https://example.com/logo.png",
          },
          category: {
            code: "economy",
          },
        },
      },
    ],
  };
}

describe("ExploreStore", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
    vi.clearAllMocks();

    mocks.fetchExploreFeed.mockResolvedValue(createExplorePayload(1, "추천 기사"));
    mocks.fetchWeatherData.mockResolvedValue({
      location: "서울",
      temperature: 12,
      condition: "맑음",
      conditionIcon: "sunny",
      high: 14,
      low: 8,
    });
    mocks.fetchExchangeRates.mockResolvedValue([
      {
        currency: "KRW",
        name: "원",
        flag: "🇰🇷",
        rate: 1450,
        changePercent: 0,
        baseCurrency: "USD",
        updatedAt: "2026-02-12",
      },
    ]);
    mocks.fetchCryptoPrices.mockResolvedValue([
      {
        symbol: "BTC",
        name: "비트코인",
        priceKrw: 97_000_000,
        priceUsd: 67_000,
        changePercent: 0,
        icon: "currency_bitcoin",
      },
    ]);
    mocks.apiGet.mockResolvedValue({ data: createExplorePayload(99, "폴백 기사") });
  });

  it("initializeExplore를 동시에 호출해도 API를 중복 호출하지 않아야 한다", async () => {
    const store = useExploreStore();

    await Promise.all([store.initializeExplore(), store.initializeExplore()]);

    expect(mocks.fetchExploreFeed).toHaveBeenCalledTimes(1);
    expect(mocks.fetchWeatherData).toHaveBeenCalledTimes(1);
    expect(mocks.fetchExchangeRates).toHaveBeenCalledTimes(1);
    expect(mocks.fetchCryptoPrices).toHaveBeenCalledTimes(1);
  });

  it("기사 데이터가 캐시에 있으면 동일 탭 재요청 시 네트워크를 다시 호출하지 않아야 한다", async () => {
    const store = useExploreStore();

    await store.fetchArticles();
    await store.fetchArticles();

    expect(mocks.fetchExploreFeed).toHaveBeenCalledTimes(1);
    expect(store.articles[0]?.id).toBe(1);
  });

  it("탭 전환 중 이전 탭 응답이 늦게 와도 현재 탭 데이터를 덮어쓰면 안 된다", async () => {
    const store = useExploreStore();
    const deferred: {
      recommendedResolve?: (value: unknown) => void;
      topResolve?: (value: unknown) => void;
    } = {};

    mocks.fetchExploreFeed.mockImplementation(({ tab }: { tab: string }) => {
      return new Promise((resolve) => {
        if (tab === "recommended") {
          deferred.recommendedResolve = resolve;
        } else {
          deferred.topResolve = resolve;
        }
      });
    });

    const recommendedPromise = store.fetchArticles({ force: true });
    store.setActiveTab("top");
    const topPromise = store.fetchArticles({ force: true });

    if (deferred.recommendedResolve) {
      deferred.recommendedResolve(createExplorePayload(1, "추천 기사"));
    }
    await recommendedPromise;

    if (deferred.topResolve) {
      deferred.topResolve(createExplorePayload(2, "인기 기사"));
    }
    await topPromise;

    expect(store.activeTabId).toBe("top");
    expect(store.articles[0]?.id).toBe(2);
    expect(store.articles[0]?.title).toBe("인기 기사");
  });
});
