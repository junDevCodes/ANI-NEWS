import { defineStore } from "pinia";
import { computed, ref } from "vue";
import {
  fetchArticleDetail,
  toggleArticleLike,
} from "@/entities/article/api/articleApi";
import type { ArticleDetailApiResponse } from "@/entities/article/model/types";
import { logWarn } from "@/shared/lib/logger";
import { getApiErrorMessage } from "@/shared/lib/normalization";

/**
 * 뉴스 상세 페이지 스토어
 *
 * 백엔드 API 응답을 그대로 저장하고, computed로 편의 접근자를 제공합니다.
 * normalize 함수 없이 타입 안정성을 보장합니다.
 */
export const useNewsDetailStore = defineStore("newsDetail", () => {
  // ============================================
  // State
  // ============================================

  /** 백엔드 응답을 그대로 저장 */
  const articleResponse = ref<ArticleDetailApiResponse | null>(null);
  const isLoading = ref(false);
  const error = ref<string | null>(null);

  // ============================================
  // Computed (편의 접근자)
  // ============================================

  /** 기사 데이터 */
  const article = computed(() => articleResponse.value?.data ?? null);

  /** 기사 속성 (attributes) */
  const attrs = computed(() => article.value?.attributes ?? null);

  /** 기사 관계 (relationships) */
  const rels = computed(() => article.value?.relationships ?? null);

  // ============================================
  // Actions
  // ============================================

  /**
   * 기사 상세 정보 조회
   * @param articleId 기사 ID
   */
  async function loadArticle(articleId: number): Promise<void> {
    isLoading.value = true;
    error.value = null;

    try {
      const response = await fetchArticleDetail(articleId);
      articleResponse.value = response as ArticleDetailApiResponse;
    } catch (err) {
      error.value = getApiErrorMessage(err);
      logWarn("기사 상세 조회 실패", { articleId, reason: error.value });
    } finally {
      isLoading.value = false;
    }
  }

  /**
   * 좋아요 토글
   * 낙관적 업데이트를 사용하여 즉각적인 UI 반응을 제공합니다.
   */
  async function toggleLike(): Promise<void> {
    if (!article.value || !attrs.value) return;

    const currentLiked = attrs.value.is_liked;
    const articleId = article.value.id;

    try {
      // 낙관적 업데이트
      attrs.value.is_liked = !currentLiked;
      attrs.value.like_count += currentLiked ? -1 : 1;

      await toggleArticleLike(articleId, currentLiked);
    } catch (err) {
      // 실패 시 롤백
      attrs.value.is_liked = currentLiked;
      attrs.value.like_count += currentLiked ? 1 : -1;

      logWarn("좋아요 토글 실패", {
        articleId,
        reason: getApiErrorMessage(err),
      });
    }
  }

  /**
   * 스토어 초기화
   * 컴포넌트 언마운트 시 호출하여 메모리 정리
   */
  function reset(): void {
    articleResponse.value = null;
    isLoading.value = false;
    error.value = null;
  }

  // ============================================
  // Return
  // ============================================

  return {
    // 원본 데이터
    articleResponse,

    // 편의 computed
    article,
    attrs,
    rels,

    // 상태
    isLoading,
    error,

    // 액션
    loadArticle,
    toggleLike,
    reset,
  };
});
