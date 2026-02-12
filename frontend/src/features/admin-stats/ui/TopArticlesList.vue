<script setup lang="ts">
import type { TopArticle } from "@/entities/admin-stats/model/types";

defineProps<{
  articles: TopArticle[];
}>();
</script>

<template>
  <div class="bg-white rounded-2xl p-6 shadow-sm border border-gray-100">
    <h2 class="text-lg font-bold text-gray-800 mb-6 flex items-center gap-2">
      <span class="w-1 h-5 bg-yellow-500 rounded-full"></span>
      Top 10 Articles
    </h2>

    <div
      v-if="articles.length === 0"
      class="text-center text-gray-400 py-8"
    >
      해당 기간에 기사가 없습니다.
    </div>

    <div v-else class="space-y-4 max-h-[320px] overflow-y-auto pr-2 custom-scrollbar">
      <div
        v-for="(article, idx) in articles"
        :key="article.id"
        class="flex items-start gap-3 p-3 rounded-xl hover:bg-gray-50 transition-colors group"
      >
        <span class="flex-shrink-0 w-6 h-6 flex items-center justify-center rounded-full bg-gray-100 text-xs font-bold text-gray-500 group-hover:bg-blue-100 group-hover:text-blue-600 transition-colors">
          {{ idx + 1 }}
        </span>
        <div class="flex-1 min-w-0">
          <div class="text-sm font-medium text-gray-900 truncate group-hover:text-blue-600 transition-colors">
            {{ article.title }}
          </div>
          <div class="text-xs text-gray-400 mt-1">
            {{ article.category || "미분류" }}
          </div>
        </div>
        <div class="flex items-center gap-3 text-xs text-gray-400 flex-shrink-0">
          <span class="flex items-center gap-1">
            <span class="material-symbols-outlined text-[14px]">visibility</span>
            {{ article.view_count }}
          </span>
          <span class="flex items-center gap-1">
            <span class="material-symbols-outlined text-[14px]">favorite</span>
            {{ article.like_count }}
          </span>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.custom-scrollbar::-webkit-scrollbar {
  width: 4px;
}
.custom-scrollbar::-webkit-scrollbar-track {
  background: transparent;
}
.custom-scrollbar::-webkit-scrollbar-thumb {
  background-color: #e2e8f0;
  border-radius: 20px;
}
</style>
