/**
 * 기사 API 서비스 모듈
 *
 * 기사 목록, 상세, 검색, 추천, 좋아요 관련 API를 호출합니다.
 */

import type { ArticleCategory } from "@/entities/article/model/types";
import { apiClient } from "@/shared/api/client";

// ============================================
// 요청/응답 타입
// ============================================

/** 기사 목록 요청 파라미터 */
export interface ArticleListParams {
  category?: ArticleCategory;
  sort?: "latest" | "popular";
  page?: number;
  page_size?: number;
}

/** 기사 검색 요청 파라미터 */
export interface ArticleSearchParams {
  q: string;
  page?: number;
  limit?: number;
  category?: string;
}

/** 기사 추천 요청 파라미터 */
export interface ArticleCuratedParams {
  algorithm?: "cosine" | "category" | "keyword" | "hybrid";
  category?: string;
  page?: number;
  limit?: number;
}

// ============================================
// API 함수
// ============================================

/** 기사 목록 조회 */
export async function fetchArticleList(params: ArticleListParams = {}) {
  const response = await apiClient.get("/articles/", { params });
  return response.data;
}

/** 기사 상세 조회 */
export async function fetchArticleDetail(articleId: number) {
  const response = await apiClient.get(`/articles/${articleId}`);
  return response.data;
}

/** 기사 검색 */
export async function searchArticles(params: ArticleSearchParams) {
  const response = await apiClient.get("/articles/search", { params });
  return response.data;
}

/** 추천 기사 조회 */
export async function fetchCuratedArticles(params: ArticleCuratedParams = {}) {
  const response = await apiClient.get("/articles/curated", { params });
  return response.data;
}

/** 기사 좋아요 토글 */
export async function toggleArticleLike(
  articleId: number,
  isCurrentlyLiked: boolean,
) {
  if (isCurrentlyLiked) {
    const response = await apiClient.delete(`/articles/${articleId}/like`);
    return response.data;
  }
  const response = await apiClient.post(`/articles/${articleId}/like`);
  return response.data;
}

/** 기사 좋아요 상태 조회 */
export async function fetchArticleLikeStatus(articleId: number) {
  const response = await apiClient.get(`/articles/${articleId}/like`);
  return response.data;
}

/** 기사 AI 요약 생성 */
export async function summarizeArticle(articleId: number) {
  const response = await apiClient.post(`/articles/${articleId}/summarize`);
  return response.data;
}

/** 기사 AI 요약 일괄 생성 (백그라운드, fire-and-forget) */
export function batchSummarizeArticles(articleIds: number[]): void {
  if (articleIds.length === 0) return;
  apiClient
    .post("/articles/batch-summarize", { article_ids: articleIds })
    .catch(() => {});
}

/** 기사 관련 종목 조회 */
export async function fetchArticleStocks(articleId: number) {
  const response = await apiClient.get(`/articles/${articleId}/stocks`);
  return response.data;
}

/** 개인화 탐색 피드 요청 파라미터 */
export interface ExploreParams {
  tab?: "recommended" | "top" | "tech";
  category?: string;
  page?: number;
  page_size?: number;
}

/** 개인화 탐색 피드 조회 */
export async function fetchExploreFeed(params: ExploreParams = {}) {
  const response = await apiClient.get("/articles/explore", { params });
  return response.data;
}

/** 읽기 시간 보고 */
export async function reportReadingTime(
  articleId: number,
  durationSeconds: number,
) {
  const response = await apiClient.post(
    `/articles/${articleId}/reading-time`,
    { duration_seconds: durationSeconds },
  );
  return response.data;
}
