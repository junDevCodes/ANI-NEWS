<script setup lang="ts">
/**
 * ArticleHeroCard 컴포넌트
 * 대형 히어로 기사 카드 (피처드 뉴스)
 */
import type { ExploreArticle } from '@/entities/explore'

// ============================================
// Props 정의
// ============================================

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
          <span class="material-symbols-outlined text-xs">schedule</span>
          <span>게시됨 {{ article.publishedAt }}</span>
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
          class="flex items-center pt-2"
          :class="reversed ? 'justify-end gap-4' : 'justify-between'"
        >
          <!-- 역방향: 액션 먼저 -->
          <template v-if="reversed">
            <div class="flex items-center gap-4 text-slate-400">
              <span
                class="material-symbols-outlined text-xl hover:text-slate-900 dark:hover:text-white transition-colors"
                @click.stop="$emit('likeClick', article.id)"
              >
                favorite
              </span>
              <span class="material-symbols-outlined text-xl hover:text-slate-900 dark:hover:text-white transition-colors">
                more_horiz
              </span>
            </div>
            <div class="flex items-center gap-2">
              <span class="text-xs font-semibold text-slate-500">
                {{ article.sourceCount }} 출처
              </span>
              <img
                v-if="article.sourceLogoUrl"
                :src="article.sourceLogoUrl"
                alt="출처 로고"
                class="w-5 h-5 rounded-full object-cover"
              />
            </div>
          </template>

          <!-- 기본: 출처 먼저 -->
          <template v-else>
            <div class="flex items-center gap-2">
              <img
                v-if="article.sourceLogoUrl"
                :src="article.sourceLogoUrl"
                alt="출처 로고"
                class="w-5 h-5 rounded-full object-cover"
              />
              <span class="text-xs font-semibold text-slate-500">
                {{ article.sourceCount }} 출처
              </span>
            </div>
            <div class="flex items-center gap-4 text-slate-400">
              <span
                class="material-symbols-outlined text-xl hover:text-slate-900 dark:hover:text-white transition-colors"
                @click.stop="$emit('likeClick', article.id)"
              >
                favorite
              </span>
              <span class="material-symbols-outlined text-xl hover:text-slate-900 dark:hover:text-white transition-colors">
                more_horiz
              </span>
            </div>
          </template>
        </div>
      </div>

      <!-- 이미지 영역 -->
      <div
        class="w-full md:w-[320px] h-[210px] rounded-2xl overflow-hidden shadow-sm"
      >
        <img
          :src="article.imageUrl"
          :alt="article.title"
          class="w-full h-full object-cover transition-opacity duration-300"
        />
      </div>
    </div>
  </article>
</template>
