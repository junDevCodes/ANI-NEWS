<script setup lang="ts">
/**
 * ArticleSmallCard 컴포넌트
 * 소형 기사 카드 (glass-card 스타일)
 */
import { ref } from 'vue';
import type { ExploreArticle } from '@/entities/explore'
import { Icon } from '@/shared/ui';
import { getCategoryStyle } from '@/shared/lib/categoryStyle';

const showImage = ref(true);

function handleImageError() {
  showImage.value = false;
}

// ============================================
// Props 정의
// ============================================

interface Props {
  /** 기사 데이터 */
  article: ExploreArticle
}

defineProps<Props>()

// ============================================
// Emits 정의
// ============================================

defineEmits<{
  click: [articleId: number]
  likeClick: [articleId: number]
}>()
</script>

<template>
  <div
    class="glass-card rounded-2xl p-4 flex flex-col gap-3 group cursor-pointer"
    @click="$emit('click', article.id)"
  >
    <!-- 이미지 / Placeholder -->
    <div class="h-32 rounded-xl overflow-hidden">
      <img
        v-if="article.imageUrl && showImage"
        :src="article.imageUrl"
        :alt="article.title"
        referrerpolicy="no-referrer"
        class="w-full h-full object-cover transition-opacity duration-300"
        @error="handleImageError"
      />
      <div
        v-else
        class="w-full h-full bg-gradient-to-br flex items-center justify-center"
        :class="getCategoryStyle(article.category).gradient"
      >
        <Icon
          :name="getCategoryStyle(article.category).icon"
          class="text-4xl text-white/15"
        />
      </div>
    </div>

    <!-- 제목 -->
    <h3 class="font-bold text-sm leading-tight line-clamp-2">
      {{ article.title }}
    </h3>

    <!-- 하단 메타 -->
    <div class="mt-auto flex items-center justify-end gap-2">
      <Icon
        name="favorite"
        class="text-lg text-slate-300 hover:text-red-400 transition-colors"
        :class="{ 'text-red-500': article.isLiked }"
        :filled="article.isLiked"
        @click.stop="$emit('likeClick', article.id)"
      />
      <div class="flex items-center gap-1.5">
        <img
          v-if="article.sourceLogoUrl"
          :src="article.sourceLogoUrl"
          alt="출처 로고"
          referrerpolicy="no-referrer"
          class="w-4 h-4 rounded-full"
          @error="($event.target as HTMLImageElement).style.display = 'none'"
        />
        <span class="material-symbols-outlined text-xs text-slate-400">favorite</span>
        <span class="text-[10px] text-slate-400">
          {{ article.likeCount }}
        </span>
      </div>
    </div>
  </div>
</template>
