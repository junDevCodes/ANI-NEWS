import { toggleArticleLike } from "@/entities/article/api/articleApi";
import {
  articleQueryKeys,
  newsDetailQueryOptions,
} from "@/entities/article/api/articleQueries";
import type { ArticleDetailApiResponse } from "@/entities/article/model/types";
import { queryClient } from "@/shared/api/queryClient";
import { logWarn } from "@/shared/lib/logger";
import { getApiErrorMessage } from "@/shared/lib/normalization";
import { defineStore } from "pinia";
import { computed, ref } from "vue";

export const useNewsDetailStore = defineStore("newsDetail", () => {
  const articleResponse = ref<ArticleDetailApiResponse | null>(null);
  const isLoading = ref(false);
  const error = ref<string | null>(null);

  const article = computed(() => articleResponse.value?.data ?? null);
  const attrs = computed(() => article.value?.attributes ?? null);
  const rels = computed(() => article.value?.relationships ?? null);

  async function loadArticle(articleId: number): Promise<void> {
    isLoading.value = true;
    error.value = null;

    try {
      const response = await queryClient.fetchQuery(
        newsDetailQueryOptions(articleId),
      );
      articleResponse.value = response as ArticleDetailApiResponse;
    } catch (err) {
      error.value = getApiErrorMessage(err);
      logWarn("기사 상세 조회 실패", { articleId, reason: error.value });
    } finally {
      isLoading.value = false;
    }
  }

  async function toggleLike(): Promise<void> {
    if (!article.value || !attrs.value) {
      return;
    }

    const currentLiked = attrs.value.is_liked;
    const articleId = article.value.id;

    try {
      attrs.value.is_liked = !currentLiked;
      attrs.value.like_count += currentLiked ? -1 : 1;

      await toggleArticleLike(articleId, currentLiked);
      queryClient.setQueryData(
        articleQueryKeys.newsDetail(articleId),
        articleResponse.value,
      );

      void queryClient.invalidateQueries({
        queryKey: articleQueryKeys.news(),
      });
    } catch (err) {
      attrs.value.is_liked = currentLiked;
      attrs.value.like_count += currentLiked ? 1 : -1;

      queryClient.setQueryData(
        articleQueryKeys.newsDetail(articleId),
        articleResponse.value,
      );

      logWarn("좋아요 토글 실패", {
        articleId,
        reason: getApiErrorMessage(err),
      });
    }
  }

  function reset(): void {
    articleResponse.value = null;
    isLoading.value = false;
    error.value = null;
  }

  return {
    articleResponse,
    article,
    attrs,
    rels,
    isLoading,
    error,
    loadArticle,
    toggleLike,
    reset,
  };
});
