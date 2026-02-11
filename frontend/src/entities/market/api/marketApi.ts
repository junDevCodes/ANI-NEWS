/**
 * 마켓 API 서비스 모듈
 *
 * 시장 지수, 트렌딩 종목, 종목 상세 관련 API를 호출합니다.
 */

import type { MarketIndex, RelatedStock } from "@/entities/market/model/types";
import { apiClient } from "@/shared/api/client";

function toFiniteNumber(value: unknown): number | null {
  if (typeof value === "number" && Number.isFinite(value)) {
    return value;
  }

  if (typeof value === "string" && value.trim().length > 0) {
    const parsed = Number(value);
    if (Number.isFinite(parsed)) {
      return parsed;
    }
  }

  return null;
}

function toSafeString(value: unknown): string | null {
  if (typeof value !== "string") {
    return null;
  }

  const trimmed = value.trim();
  return trimmed.length > 0 ? trimmed : null;
}

/**
 * 백엔드 시장 지수 응답을 프론트엔드 MarketIndex로 변환합니다.
 */
export function normalizeMarketIndices(rawData: unknown): MarketIndex[] {
  if (!Array.isArray(rawData)) {
    return [];
  }

  return rawData
    .filter(
      (item): item is Record<string, unknown> =>
        item != null && typeof item === "object",
    )
    .map((item) => {
      const name = toSafeString(item.name);
      const price = toFiniteNumber(item.value);
      const changePercent = toFiniteNumber(item.change_percent);
      if (!name || price === null || changePercent === null) {
        return null;
      }

      return {
        symbol: name,
        name,
        price,
        changePercent,
        currency: "KRW",
        marketStatus: "closed" as const,
      };
    })
    .filter((item): item is NonNullable<typeof item> => item !== null);
}

/**
 * 백엔드 트렌딩 종목 응답을 프론트엔드 RelatedStock으로 변환합니다.
 */
export function normalizeTrendingStocks(rawData: unknown): RelatedStock[] {
  if (!Array.isArray(rawData)) {
    return [];
  }

  return rawData
    .filter(
      (item): item is Record<string, unknown> =>
        item != null && typeof item === "object",
    )
    .map((item) => {
      const symbol = toSafeString(item.symbol);
      const name = toSafeString(item.name);
      const price = toFiniteNumber(item.price);
      const changePercent = toFiniteNumber(item.change_percent);
      if (!symbol || !name || price === null || changePercent === null) {
        return null;
      }

      const sentimentRaw = toSafeString(item.sentiment) ?? "neutral";
      const sentiment = ["positive", "negative", "neutral"].includes(
        sentimentRaw,
      )
        ? sentimentRaw
        : "neutral";

      return {
        symbol,
        name,
        price,
        changePercent,
        sentiment: sentiment as RelatedStock["sentiment"],
      };
    })
    .filter((item): item is NonNullable<typeof item> => item !== null);
}

/** 시장 지수 조회 */
export async function fetchMarketIndices(): Promise<MarketIndex[]> {
  const response = await apiClient.get("/market/indices");
  return normalizeMarketIndices(response.data?.data);
}

/** 트렌딩 종목 조회 */
export async function fetchTrendingStocks(limit = 10): Promise<RelatedStock[]> {
  const safeLimit = Math.max(1, Math.min(Math.trunc(limit), 50));
  const response = await apiClient.get("/market/trending", {
    params: { limit: safeLimit },
  });
  return normalizeTrendingStocks(response.data?.data);
}

/** 종목 상세 조회 */
export async function fetchStockDetail(symbol: string) {
  const safeSymbol = encodeURIComponent(symbol.trim());
  const response = await apiClient.get(`/market/stocks/${safeSymbol}`);
  return response.data;
}
