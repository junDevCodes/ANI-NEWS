import { QUERY_STALE_TIMES } from "@/shared/api/queryClient";
import {
  queryOptions,
  useQuery,
  type UseQueryReturnType,
} from "@tanstack/vue-query";
import { toValue, type MaybeRefOrGetter } from "vue";
import {
  fetchArticleDetail,
  fetchArticleLikeStatus,
  fetchArticleList,
  fetchArticleStocks,
  fetchCuratedArticles,
  searchArticles,
  type ArticleCuratedParams,
  type ArticleListParams,
  type ArticleSearchParams,
} from "./articleApi";

export const articleQueryKeys = {
  news: () => ["articles"] as const,
  newsList: (params: ArticleListParams = {}) =>
    ["articles", "list", normalizeArticleListParams(params)] as const,
  newsDetail: (articleId: number) => ["articles", "detail", articleId] as const,
  recommendations: (userId: number | string, params: ArticleCuratedParams = {}) =>
    ["articles", "recommendations", userId, normalizeArticleCuratedParams(params)] as const,
  articleSearch: (params: ArticleSearchParams) =>
    ["articles", "search", normalizeArticleSearchParams(params)] as const,
  articleLikeStatus: (articleId: number) =>
    ["articles", "likeStatus", articleId] as const,
  articleStocks: (articleId: number) => ["articles", "stocks", articleId] as const,
};

function normalizeArticleListParams(params: ArticleListParams) {
  return {
    category: params.category ?? null,
    sort: params.sort ?? "latest",
    page: params.page ?? 1,
    page_size: params.page_size ?? 12,
  };
}

function normalizeArticleSearchParams(params: ArticleSearchParams) {
  return {
    q: params.q.trim(),
    page: params.page ?? 1,
    limit: params.limit ?? 20,
    category: params.category ?? null,
  };
}

function normalizeArticleCuratedParams(params: ArticleCuratedParams) {
  return {
    algorithm: params.algorithm ?? "hybrid",
    category: params.category ?? null,
    page: params.page ?? 1,
    limit: params.limit ?? 20,
  };
}

export function newsListQueryOptions(params: ArticleListParams = {}) {
  return queryOptions({
    queryKey: articleQueryKeys.newsList(params),
    queryFn: () => fetchArticleList(params),
    staleTime: QUERY_STALE_TIMES.newsList,
  });
}

export function newsDetailQueryOptions(articleId: number) {
  return queryOptions({
    queryKey: articleQueryKeys.newsDetail(articleId),
    queryFn: () => fetchArticleDetail(articleId),
    staleTime: QUERY_STALE_TIMES.newsDetail,
  });
}

export function recommendationQueryOptions(
  userId: number | string,
  params: ArticleCuratedParams = {},
) {
  return queryOptions({
    queryKey: articleQueryKeys.recommendations(userId, params),
    queryFn: () => fetchCuratedArticles(params),
    staleTime: QUERY_STALE_TIMES.recommendations,
  });
}

export function articleSearchQueryOptions(params: ArticleSearchParams) {
  return queryOptions({
    queryKey: articleQueryKeys.articleSearch(params),
    queryFn: () => searchArticles(params),
  });
}

export function articleLikeStatusQueryOptions(articleId: number) {
  return queryOptions({
    queryKey: articleQueryKeys.articleLikeStatus(articleId),
    queryFn: () => fetchArticleLikeStatus(articleId),
  });
}

export function articleStocksQueryOptions(articleId: number) {
  return queryOptions({
    queryKey: articleQueryKeys.articleStocks(articleId),
    queryFn: () => fetchArticleStocks(articleId),
  });
}

export function useNewsListQuery(
  params: MaybeRefOrGetter<ArticleListParams> = {},
): UseQueryReturnType<Awaited<ReturnType<typeof fetchArticleList>>, Error> {
  return useQuery(() => newsListQueryOptions(toValue(params)));
}

export function useNewsDetailQuery(
  articleId: MaybeRefOrGetter<number | null | undefined>,
): UseQueryReturnType<Awaited<ReturnType<typeof fetchArticleDetail>>, Error> {
  return useQuery(() => {
    const resolvedId = toValue(articleId);
    return {
      ...newsDetailQueryOptions(resolvedId ?? 0),
      enabled:
        typeof resolvedId === "number" &&
        Number.isInteger(resolvedId) &&
        resolvedId > 0,
    };
  });
}

export function useRecommendationQuery(
  userId: MaybeRefOrGetter<number | string | null | undefined>,
  params: MaybeRefOrGetter<ArticleCuratedParams> = {},
): UseQueryReturnType<Awaited<ReturnType<typeof fetchCuratedArticles>>, Error> {
  return useQuery(() => {
    const resolvedUserId = toValue(userId);
    const enabled =
      (typeof resolvedUserId === "number" &&
        Number.isInteger(resolvedUserId) &&
        resolvedUserId > 0) ||
      (typeof resolvedUserId === "string" && resolvedUserId.trim().length > 0);

    const fallbackUserId =
      resolvedUserId ?? "__missing_user_for_recommendation_query__";

    return {
      ...recommendationQueryOptions(fallbackUserId, toValue(params)),
      enabled,
    };
  });
}
