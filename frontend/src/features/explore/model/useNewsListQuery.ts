import { useNewsListQuery as useArticleNewsListQuery } from "@/entities/article";
import type { ExploreArticle } from "@/entities/explore";
import { normalizeExploreArticles } from "@/features/explore/lib/mappers";
import { computed } from "vue";

export function useNewsListQuery() {
  const query = useArticleNewsListQuery({
    sort: "latest",
    page_size: 12,
  });

  const articles = computed<ExploreArticle[]>(() =>
    normalizeExploreArticles(query.data.value),
  );

  return {
    ...query,
    articles,
  };
}
