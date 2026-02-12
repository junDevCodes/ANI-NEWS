import { defineStore } from "pinia";
import { computed, ref } from "vue";
import {
  fetchArticleDetail,
  summarizeArticle,
  toggleArticleLike,
} from "@/entities/article/api/articleApi";
import type {
  ArticleDetailApiResponse,
  AiSummaryStructured,
} from "@/entities/article/model/types";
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

  /** AI 요약 상태 */
  const aiSummaryRaw = ref<string | null>(null);
  const isSummarizing = ref(false);
  const summarizeError = ref(false);

  // ============================================
  // Computed (편의 접근자)
  // ============================================

  /** 기사 데이터 */
  const article = computed(() => articleResponse.value?.data ?? null);

  /** 기사 속성 (attributes) */
  const attrs = computed(() => article.value?.attributes ?? null);

  /** 기사 관계 (relationships) */
  const rels = computed(() => article.value?.relationships ?? null);

  /** 구조화된 AI 요약 (JSON 파싱 성공 시) */
  const aiSummaryStructured = computed<AiSummaryStructured | null>(() => {
    if (!aiSummaryRaw.value) return null;
    try {
      const parsed = JSON.parse(aiSummaryRaw.value);
      if (parsed && typeof parsed.headline === "string" && typeof parsed.summary === "string") {
        return parsed as AiSummaryStructured;
      }
      return null;
    } catch {
      return null;
    }
  });

  /** 레거시 텍스트 요약 (JSON 파싱 실패 시 plain text) */
  const aiSummaryLegacy = computed<string | null>(() => {
    if (!aiSummaryRaw.value) return null;
    if (aiSummaryStructured.value) return null;
    return aiSummaryRaw.value;
  });

  /** 하위호환용: structured면 summary 필드, 아니면 legacy */
  const aiSummary = computed<string | null>(() => {
    if (aiSummaryStructured.value) return aiSummaryStructured.value.summary;
    return aiSummaryLegacy.value;
  });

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
    aiSummaryRaw.value = null;
    summarizeError.value = false;

    try {
      const response = await fetchArticleDetail(articleId);
      articleResponse.value = response as ArticleDetailApiResponse;

      // ai_summary가 이미 있으면 즉시 사용
      const existing = response.data?.attributes?.ai_summary;
      if (existing) {
        aiSummaryRaw.value = existing;
      } else {
        // 없으면 비동기로 요약 요청
        void loadAiSummary(articleId);
      }
    } catch (err) {
      error.value = getApiErrorMessage(err);
      logWarn("기사 상세 조회 실패", { articleId, reason: error.value });
    } finally {
      isLoading.value = false;
    }
  }

  /**
   * AI 요약 비동기 로딩
   */
  async function loadAiSummary(articleId: number): Promise<void> {
    isSummarizing.value = true;
    summarizeError.value = false;
    try {
      const res = await summarizeArticle(articleId);
      aiSummaryRaw.value = res.data.ai_summary;
    } catch {
      summarizeError.value = true;
    } finally {
      isSummarizing.value = false;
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
    aiSummaryRaw.value = null;
    isSummarizing.value = false;
    summarizeError.value = false;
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

    // AI 요약 상태
    aiSummary,
    aiSummaryStructured,
    aiSummaryLegacy,
    isSummarizing,
    summarizeError,

    // 액션
    loadArticle,
    toggleLike,
    reset,
  };
});
