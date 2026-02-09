/**
 * 기사 API 서비스 모듈
 *
 * 기사 목록, 상세, 검색, 추천, 좋아요 관련 API를 호출합니다.
 */

import { apiClient } from './client'
import type { ArticleCategory } from '@/types'

// ============================================
// 요청/응답 타입
// ============================================

/** 기사 목록 요청 파라미터 */
export interface ArticleListParams {
  category?: ArticleCategory
  sort?: 'latest' | 'popular'
  page?: number
  page_size?: number
}

/** 기사 검색 요청 파라미터 */
export interface ArticleSearchParams {
  q: string
  page?: number
  limit?: number
  category?: string
}

/** 기사 추천 요청 파라미터 */
export interface ArticleCuratedParams {
  algorithm?: 'cosine' | 'category' | 'keyword' | 'hybrid'
  category?: string
  page?: number
  limit?: number
}

// ============================================
// API 함수
// ============================================

/** 기사 목록 조회 */
export async function fetchArticleList(params: ArticleListParams = {}) {
  const response = await apiClient.get('/api/v1/articles/', { params })
  return response.data
}

/** 기사 상세 조회 */
export async function fetchArticleDetail(articleId: number) {
  const response = await apiClient.get(`/api/v1/articles/${articleId}`)
  return response.data
}

/** 기사 검색 */
export async function searchArticles(params: ArticleSearchParams) {
  const response = await apiClient.get('/api/v1/articles/search', { params })
  return response.data
}

/** 추천 기사 조회 */
export async function fetchCuratedArticles(params: ArticleCuratedParams = {}) {
  const response = await apiClient.get('/api/v1/articles/curated', { params })
  return response.data
}

/** 기사 좋아요 토글 */
export async function toggleArticleLike(articleId: number, isCurrentlyLiked: boolean) {
  if (isCurrentlyLiked) {
    const response = await apiClient.delete(`/api/v1/articles/${articleId}/like`)
    return response.data
  }
  const response = await apiClient.post(`/api/v1/articles/${articleId}/like`)
  return response.data
}

/** 기사 좋아요 상태 조회 */
export async function fetchArticleLikeStatus(articleId: number) {
  const response = await apiClient.get(`/api/v1/articles/${articleId}/like`)
  return response.data
}

/** 기사 관련 종목 조회 */
export async function fetchArticleStocks(articleId: number) {
  const response = await apiClient.get(`/api/v1/articles/${articleId}/stocks`)
  return response.data
}
