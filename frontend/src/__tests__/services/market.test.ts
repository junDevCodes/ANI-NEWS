import {
  fetchStockDetail,
  fetchTrendingStocks,
  normalizeMarketIndices,
  normalizeTrendingStocks,
} from "@/entities/market/api/marketApi";
import { apiClient } from "@/shared/api/client";
import { beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("@/shared/api/client", () => ({
  apiClient: {
    get: vi.fn(),
  },
}));

describe("market API", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("시장 지수 정규화 시 비정상 항목을 제거해야 한다", () => {
    const normalized = normalizeMarketIndices([
      { name: "KOSPI", value: 2500.12, change_percent: -1.2 },
      { name: "", value: 100, change_percent: 1 },
      { name: "KOSDAQ", value: "invalid", change_percent: 0.2 },
    ]);

    expect(normalized).toHaveLength(1);
    expect(normalized[0].symbol).toBe("KOSPI");
  });

  it("트렌딩 종목 정규화 시 숫자 문자열을 허용해야 한다", () => {
    const normalized = normalizeTrendingStocks([
      {
        symbol: "005930",
        name: "삼성전자",
        price: "75000",
        change_percent: "1.2",
        sentiment: "positive",
      },
    ]);

    expect(normalized).toHaveLength(1);
    expect(normalized[0].price).toBe(75000);
    expect(normalized[0].changePercent).toBe(1.2);
  });

  it("트렌딩 조회 limit를 1~50 범위로 보정해야 한다", async () => {
    vi.mocked(apiClient.get).mockResolvedValue({ data: { data: [] } });

    await fetchTrendingStocks(999);

    expect(apiClient.get).toHaveBeenCalledWith("/market/trending", {
      params: { limit: 50 },
    });
  });

  it("종목 상세 조회 시 심볼을 URL 인코딩해야 한다", async () => {
    vi.mocked(apiClient.get).mockResolvedValue({ data: { ok: true } });

    await fetchStockDetail("AAPL/../../admin");

    expect(apiClient.get).toHaveBeenCalledWith(
      "/market/stocks/AAPL%2F..%2F..%2Fadmin",
    );
  });
});
