<script setup lang="ts">
import {
  ArticleHeroCard,
  ArticleSmallCard,
  MarketOverview,
  TrendingStocks,
  WeatherWidget,
} from "@/entities/explore";
import { useExploreStore } from "@/features/explore/model/exploreStore";
import { useNewsListQuery } from "@/features/explore/model/useNewsListQuery";
import { logInfo } from "@/shared/lib/logger";
import { TheHeader, TheSideNav } from "@/shared/ui";
import { computed, onMounted, watch } from "vue";
import { useRouter } from "vue-router";

const exploreStore = useExploreStore();
const newsListQuery = useNewsListQuery();
const isNewsLoading = computed(
  () => newsListQuery.isPending.value && !newsListQuery.data.value,
);

const router = useRouter();

watch(
  () => newsListQuery.articles.value,
  (nextArticles) => {
    exploreStore.setArticles(nextArticles);
  },
  { immediate: true },
);

onMounted(() => {
  void exploreStore.initializeExplore();
});

function handleNotificationClick(): void {
  logInfo("탐색 페이지 알림 패널 요청");
}

function handleArticleClick(articleId: number): void {
  logInfo("기사 상세 이동 요청", { articleId });
  router.push({ name: "News", params: { id: articleId } });
}

function handleLikeClick(articleId: number): void {
  logInfo("탐색 페이지 좋아요 토글 요청", { articleId });
  exploreStore.toggleLike(articleId);
}

function handleStockClick(symbol: string): void {
  logInfo("종목 상세 이동 요청", { symbol });
}
</script>

<template>
  <div
    class="mesh-bg font-sans h-screen overflow-y-hidden text-slate-900 dark:text-slate-100 flex flex-col transition-colors duration-150"
  >
    <TheHeader @notification-click="handleNotificationClick" />

    <main class="flex-1 overflow-y-auto">
      <div
        v-if="isNewsLoading"
        class="max-w-[1400px] mx-auto px-6 lg:px-10 py-6 flex items-center justify-center min-h-[60vh]"
      >
        <div class="flex flex-col items-center gap-4">
          <div
            class="w-8 h-8 border-2 border-primary border-t-transparent rounded-full animate-spin"
          />
          <p class="text-sm text-slate-500">기사를 불러오는 중입니다.</p>
        </div>
      </div>

      <div
        v-else
        class="max-w-[1400px] mx-auto px-6 lg:px-10 py-8 grid grid-cols-12 gap-8"
      >
        <div class="col-span-12 lg:col-span-8 space-y-10">
          <ArticleHeroCard
            v-if="exploreStore.heroArticle"
            :article="exploreStore.heroArticle"
            @click="handleArticleClick"
            @like-click="handleLikeClick"
          />

          <div
            v-if="exploreStore.smallArticles.length > 0"
            class="grid grid-cols-1 md:grid-cols-3 gap-6"
          >
            <ArticleSmallCard
              v-for="article in exploreStore.smallArticles"
              :key="article.id"
              :article="article"
              @click="handleArticleClick"
              @like-click="handleLikeClick"
            />
          </div>

          <ArticleHeroCard
            v-for="article in exploreStore.secondaryArticles"
            :key="article.id"
            :article="article"
            :reversed="true"
            @click="handleArticleClick"
            @like-click="handleLikeClick"
          />
        </div>

        <div class="col-span-12 lg:col-span-4 space-y-6">
          <WeatherWidget :weather="exploreStore.weather" />
          <MarketOverview :indices="exploreStore.marketIndices" />
          <TrendingStocks
            :stocks="exploreStore.trendingStocks"
            @stock-click="handleStockClick"
          />
        </div>
      </div>
    </main>

    <TheSideNav active-id="explore" />
  </div>
</template>
