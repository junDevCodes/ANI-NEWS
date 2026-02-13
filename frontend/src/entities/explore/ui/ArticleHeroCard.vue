<script setup lang="ts">
/**
 * ArticleHeroCard 컴포넌트
 * 대형 히어로 기사 카드 (피처드 뉴스)
 */
import type { ExploreArticle } from '@/entities/explore'
import { Icon } from '@/shared/ui';
import { getCategoryStyle } from '@/shared/lib/categoryStyle';
import { ref } from 'vue';

const showImage = ref(true);

interface Props {
  /** 기사 데이터 */
  article: ExploreArticle
  /** 역방향 레이아웃 (이미지 좌측) */
  reversed?: boolean
}

withDefaults(defineProps<Props>(), {
  reversed: false
})

// ============================================
// Emits 정의
// ============================================

defineEmits<{
  click: [articleId: number]
  likeClick: [articleId: number]
}>()
const formatDate = (dateString: string) => {
  if (!dateString) return ''
  const date = new Date(dateString)
  return new Intl.DateTimeFormat('ko-KR', {
    year: 'numeric',
    month: 'long',
    day: 'numeric',
    hour: 'numeric',
    minute: 'numeric',
    hour12: false,
    timeZone: 'Asia/Seoul',
  }).format(date)
}
</script>

<template>
  <article
    class="group cursor-pointer"
    :class="{ 'pt-8 border-t border-slate-200/50 dark:border-white/5': reversed }"
    @click="$emit('click', article.id)"
  >
    <div
      class="flex flex-col gap-8"
      :class="reversed ? 'md:flex-row-reverse' : 'md:flex-row'"
    >
      <!-- 텍스트 영역 -->
      <div
        class="flex-1 space-y-4"
        :class="{ 'text-right': reversed }"
      >
        <h2
          :class="[
            'font-bold tracking-tight text-slate-900 dark:text-white leading-snug group-hover:text-primary transition-colors',
            reversed ? 'text-2xl' : 'text-3xl'
          ]"
        >
          {{ article.title }}
        </h2>

        <!-- 게시 시간 -->
        <div
          class="flex items-center gap-2 text-xs text-slate-400"
          :class="{ 'justify-end': reversed }"
        >
          <Icon name="schedule" class="text-xs" />
          <span>게시됨 {{ formatDate(article.publishedAt) }}</span>
        </div>

        <!-- 요약 -->
        <p
          v-if="article.summary"
          class="text-slate-600 dark:text-slate-400 leading-relaxed"
          :class="{ 'line-clamp-3': !reversed }"
        >
          {{ article.summary }}
        </p>

        <!-- 하단 메타 정보 -->
        <div
          class="flex items-center pt-2 justify-between"
        >
          <!-- 역방향: 액션 먼저 -->
          <template v-if="reversed">
            <img
              v-if="article.sourceLogoUrl"
              :src="article.sourceLogoUrl"
              alt="출처 로고"
              referrerpolicy="no-referrer"
              class="w-5 h-5 rounded-full object-cover"
              @error="($event.target as HTMLImageElement).style.display = 'none'"
            />
            <Icon v-else name="article" class="w-5 h-5 text-slate-400" />
            <div class="flex items-center gap-2 justify-end">
              <div class="flex items-center gap-4 text-slate-400">
                <Icon
                  name="favorite"
                  class="text-xl hover:text-red-500 dark:hover:text-white transition-colors"
                  :class="{ 'text-red-500': article.isLiked }"
                  :filled="article.isLiked"
                  @click.stop="$emit('likeClick', article.id)"
                />
              </div>
              <span class="text-xs font-semibold text-slate-500">
                {{ article.likeCount }}
              </span>
            </div>
          </template>

          <!-- 기본: 출처 먼저 -->
          <template v-else>
            <img
              v-if="article.sourceLogoUrl"
              :src="article.sourceLogoUrl"
              alt="출처 로고"
              referrerpolicy="no-referrer"
              class="w-5 h-5 rounded-full object-cover"
              @error="($event.target as HTMLImageElement).style.display = 'none'"
            />
            <Icon v-else name="article" class="w-5 h-5 text-slate-400" />
            <div class="flex items-center gap-2 justify-end">
              <div class="flex items-center gap-4 text-slate-400">
                <Icon
                  name="favorite"
                  class="text-xl hover:text-red-500 dark:hover:text-white transition-colors"
                  :class="{ 'text-red-500': article.isLiked }"
                  :filled="article.isLiked"
                  @click.stop="$emit('likeClick', article.id)"
                />
              </div>
              <span class="text-xs font-semibold text-slate-500">
                {{ article.likeCount }}
              </span>
            </div>
          </template>
        </div>
      </div>

      <!-- 이미지 영역 -->
      <div
        class="w-full md:w-[320px] h-[210px] rounded-2xl overflow-hidden shadow-sm relative"
      >
        <img
          v-if="article.imageUrl && showImage"
          :src="article.imageUrl"
          :alt="article.title"
          referrerpolicy="no-referrer"
          class="w-full h-full object-cover transition-opacity duration-300"
          @error="showImage = false"
        />
        <template v-else>
          <!-- 그라디언트 + 아이콘 -->
          <div
            class="w-full h-full bg-gradient-to-br flex items-center justify-center"
            :class="getCategoryStyle(article.category).gradient"
          >
            <Icon
              :name="getCategoryStyle(article.category).icon"
              class="text-6xl text-white/15"
            />
          </div>
          <!-- 하단 스크림 + 타이틀 오버레이 -->
          <div class="absolute inset-x-0 bottom-0 bg-gradient-to-t from-black/60 to-transparent p-4">
            <p class="text-white text-sm font-semibold leading-snug line-clamp-2">
              {{ article.title }}
            </p>
          </div>
        </template>
      </div>
    </div>
  </article>
</template>
