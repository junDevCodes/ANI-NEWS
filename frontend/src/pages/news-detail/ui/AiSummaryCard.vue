<script setup lang="ts">
import { ref } from "vue";
import { Icon } from "@/shared/ui";
import type { AiSummaryStructured } from "@/entities/article/model/types";

defineProps<{
  structured: AiSummaryStructured | null;
  legacyText: string | null;
  isLoading: boolean;
  hasError: boolean;
  imageUrl: string | null;
  title: string;
}>();

const showImage = ref(true);

function handleImageLoad(event: Event) {
  const img = event.target as HTMLImageElement;
  if (img.naturalWidth < 100 || img.naturalHeight < 100) {
    showImage.value = false;
  }
}

function handleImageError() {
  showImage.value = false;
}

function changeColor(change: string): string {
  if (change === "up") return "text-red-500";
  if (change === "down") return "text-blue-500";
  return "text-slate-500 dark:text-slate-400";
}

function changeBg(change: string): string {
  if (change === "up") return "bg-red-50 dark:bg-red-900/20";
  if (change === "down") return "bg-blue-50 dark:bg-blue-900/20";
  return "bg-slate-100 dark:bg-slate-800";
}

function changeIcon(change: string): string {
  if (change === "up") return "trending_up";
  if (change === "down") return "trending_down";
  return "remove";
}
</script>

<template>
  <div
    class="relative rounded-2xl overflow-hidden border border-slate-200/60 dark:border-white/10 bg-gradient-to-br from-slate-50 via-white to-blue-50/30 dark:from-slate-900 dark:via-slate-900 dark:to-blue-950/20"
  >
    <!-- 상단 그라디언트 악센트 -->
    <div
      class="absolute top-0 left-0 right-0 h-1 bg-gradient-to-r from-primary/60 via-primary to-primary/60"
    />

    <div class="p-6">
      <!-- 헤더: AI 배지 -->
      <div class="flex items-center gap-2 mb-4">
        <div
          class="flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-primary/10 dark:bg-primary/20"
        >
          <Icon name="auto_awesome" class="text-sm text-primary" />
          <span class="text-xs font-semibold text-primary">AI 요약</span>
        </div>
      </div>

      <!-- 로딩: 스켈레톤 -->
      <div v-if="isLoading" class="space-y-4 animate-pulse">
        <div class="h-5 bg-slate-200 dark:bg-slate-700 rounded w-2/3" />
        <div class="space-y-2">
          <div class="h-4 bg-slate-200 dark:bg-slate-700 rounded w-full" />
          <div class="h-4 bg-slate-200 dark:bg-slate-700 rounded w-5/6" />
          <div class="h-4 bg-slate-200 dark:bg-slate-700 rounded w-4/6" />
        </div>
        <div class="flex gap-3">
          <div class="h-16 bg-slate-200 dark:bg-slate-700 rounded-lg flex-1" />
          <div class="h-16 bg-slate-200 dark:bg-slate-700 rounded-lg flex-1" />
          <div class="h-16 bg-slate-200 dark:bg-slate-700 rounded-lg flex-1" />
        </div>
      </div>

      <!-- 구조화된 요약 (JSON 파싱 성공) -->
      <template v-else-if="structured">
        <!-- Headline -->
        <h3
          class="text-lg font-bold text-slate-900 dark:text-white mb-3 leading-snug"
        >
          {{ structured.headline }}
        </h3>

        <!-- Summary + Thumbnail -->
        <div
          class="flex gap-4 mb-4"
          :class="{ 'flex-col sm:flex-row': imageUrl && showImage }"
        >
          <div
            v-if="imageUrl && showImage"
            class="shrink-0"
          >
            <img
              :src="imageUrl"
              :alt="title"
              referrerpolicy="no-referrer"
              class="w-full sm:w-40 h-28 object-cover rounded-lg"
              @load="handleImageLoad"
              @error="handleImageError"
            />
          </div>
          <p
            class="text-[15px] leading-relaxed text-slate-600 dark:text-slate-300 flex-1"
          >
            {{ structured.summary }}
          </p>
        </div>

        <!-- Key Facts Grid (있을 때만) -->
        <div
          v-if="structured.key_facts && structured.key_facts.length > 0"
          class="grid grid-cols-2 sm:grid-cols-3 gap-3 mb-4"
        >
          <div
            v-for="(fact, idx) in structured.key_facts"
            :key="idx"
            class="rounded-lg p-3 text-center"
            :class="changeBg(fact.change)"
          >
            <div class="flex items-center justify-center gap-1 mb-1">
              <Icon
                :name="changeIcon(fact.change)"
                class="text-sm"
                :class="changeColor(fact.change)"
              />
              <span
                class="text-xs font-medium text-slate-500 dark:text-slate-400"
              >
                {{ fact.label }}
              </span>
            </div>
            <span
              class="text-sm font-bold"
              :class="changeColor(fact.change)"
            >
              {{ fact.value }}
            </span>
          </div>
        </div>

        <!-- Key Points -->
        <ul
          v-if="structured.key_points && structured.key_points.length > 0"
          class="space-y-2"
        >
          <li
            v-for="(point, idx) in structured.key_points"
            :key="idx"
            class="flex items-start gap-2 text-sm text-slate-600 dark:text-slate-300"
          >
            <span
              class="mt-1.5 w-1.5 h-1.5 rounded-full bg-primary/60 shrink-0"
            />
            <span>{{ point }}</span>
          </li>
        </ul>
      </template>

      <!-- 레거시 텍스트 (JSON 파싱 실패 시 plain text) -->
      <template v-else-if="legacyText">
        <div
          class="flex gap-4"
          :class="{ 'flex-col sm:flex-row': imageUrl && showImage }"
        >
          <div
            v-if="imageUrl && showImage"
            class="shrink-0"
          >
            <img
              :src="imageUrl"
              :alt="title"
              referrerpolicy="no-referrer"
              class="w-full sm:w-40 h-28 object-cover rounded-lg"
              @load="handleImageLoad"
              @error="handleImageError"
            />
          </div>
          <p
            class="text-[15px] leading-relaxed text-slate-600 dark:text-slate-300 flex-1"
          >
            {{ legacyText }}
          </p>
        </div>
      </template>

      <!-- AI 요약 없음 → 생성 중 안내 -->
      <div
        v-else
        class="flex items-center gap-3 py-2"
      >
        <div class="w-5 h-5 border-2 border-primary/40 border-t-primary rounded-full animate-spin shrink-0" />
        <div>
          <p class="text-sm text-slate-600 dark:text-slate-300">AI가 요약을 생성하고 있습니다</p>
          <p class="text-xs text-slate-400 dark:text-slate-500 mt-0.5">잠시 후 새로고침하면 요약이 표시됩니다</p>
        </div>
      </div>
    </div>

    <!-- 하단 그라디언트 악센트 -->
    <div
      class="absolute bottom-0 left-0 right-0 h-0.5 bg-gradient-to-r from-transparent via-primary/30 to-transparent"
    />
  </div>
</template>
