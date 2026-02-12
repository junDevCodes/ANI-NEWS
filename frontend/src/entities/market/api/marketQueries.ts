import { queryOptions, useQuery } from "@tanstack/vue-query";
import { toValue, type MaybeRefOrGetter } from "vue";
import {
  fetchMarketIndices,
  fetchStockDetail,
  fetchTrendingStocks,
} from "./marketApi";

export const marketQueryKeys = {
  indices: () => ["market", "indices"] as const,
  trending: (limit: number) => ["market", "trending", limit] as const,
  stockDetail: (symbol: string) => ["market", "stockDetail", symbol] as const,
};

export function marketIndicesQueryOptions() {
  return queryOptions({
    queryKey: marketQueryKeys.indices(),
    queryFn: fetchMarketIndices,
  });
}

export function trendingStocksQueryOptions(limit = 10) {
  const safeLimit = Math.max(1, Math.min(Math.trunc(limit), 50));
  return queryOptions({
    queryKey: marketQueryKeys.trending(safeLimit),
    queryFn: () => fetchTrendingStocks(safeLimit),
  });
}

export function stockDetailQueryOptions(symbol: string) {
  const normalizedSymbol = symbol.trim().toUpperCase();
  return queryOptions({
    queryKey: marketQueryKeys.stockDetail(normalizedSymbol),
    queryFn: () => fetchStockDetail(normalizedSymbol),
  });
}

export function useMarketIndicesQuery() {
  return useQuery(marketIndicesQueryOptions());
}

export function useTrendingStocksQuery(limit: MaybeRefOrGetter<number> = 10) {
  return useQuery(() => trendingStocksQueryOptions(toValue(limit)));
}

export function useStockDetailQuery(
  symbol: MaybeRefOrGetter<string | null | undefined>,
) {
  return useQuery(() => {
    const resolvedSymbol = toValue(symbol)?.trim() ?? "";
    return {
      ...stockDetailQueryOptions(resolvedSymbol),
      enabled: resolvedSymbol.length > 0,
    };
  });
}
