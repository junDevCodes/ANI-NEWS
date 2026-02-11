<script setup lang="ts">
import { SUGGESTION_TAGS } from "@/features/search/model/searchStore";
import type { SuggestionTag } from "@/entities/search/model/types";
import { logInfo } from "@/shared/lib/logger";
import { SuggestionTags, TheHeader, TheSideNav } from "@/shared/ui";
import { ref } from "vue";
import { useRouter } from "vue-router";
import HeroSection from "./HeroSection.vue";
import SearchBox from "./SearchBox.vue";
import SearchModal from "./SearchModal.vue";

const router = useRouter();
const searchQuery = ref("");
const isSubmitting = ref(false);
const searchBoxRef = ref<InstanceType<typeof SearchBox> | null>(null);
const isSearchModalOpen = ref(false);

function handleNotificationClick(): void {
  logInfo("알림 패널 요청");
}

async function handleSearch(): Promise<void> {
  const normalized = searchQuery.value.trim();
  if (!normalized) {
    return;
  }
  isSubmitting.value = true;
  try {
    await router.push({
      name: "Chat",
      query: {
        q: normalized,
        t: String(Date.now()),
      },
    });
  } finally {
    isSubmitting.value = false;
  }
  searchQuery.value = "";
  if (searchBoxRef.value && typeof searchBoxRef.value.clear === "function") {
    searchBoxRef.value.clear();
  }
}

function handleAttachClick(): void {
  logInfo("파일 첨부 버튼 클릭");
}

function handleWebSearchClick(): void {
  logInfo("웹 검색 토글 버튼 클릭");
}

function handleNewsSearchClick(): void {
  logInfo("뉴스 검색 버튼 클릭");
  isSearchModalOpen.value = true;
}

async function handleNewsSearch(query: string): Promise<void> {
  logInfo(`뉴스 검색: ${query}`);
  isSubmitting.value = true;
  try {
    await router.push({
      name: "Chat",
      query: {
        q: query,
        t: String(Date.now()),
      },
    });
  } finally {
    isSubmitting.value = false;
  }
}

function handleVoiceClick(): void {
  logInfo("음성 입력 버튼 클릭");
}

async function handleTagClick(tag: SuggestionTag): Promise<void> {
  searchQuery.value = tag.label;
  await handleSearch();
}
</script>

<template>
  <div
    class="mesh-bg font-sans text-slate-900 dark:text-slate-100 h-screen flex flex-col transition-colors duration-150 overflow-y-hidden">
    <TheHeader @notification-click="handleNotificationClick" />

    <main class="flex-1 flex flex-col items-center justify-center px-4 sm:px-6 pt-14 pb-8 relative">
      <div class="w-full max-w-[840px] flex flex-col items-center">
        <HeroSection />
        <SearchBox ref="searchBoxRef" v-model="searchQuery" :is-loading="isSubmitting" :disabled="isSubmitting"
          @submit="handleSearch" @attach-click="handleAttachClick" @web-search-click="handleWebSearchClick"
          @voice-click="handleVoiceClick" />
        <SuggestionTags :tags="SUGGESTION_TAGS" :disabled="isSubmitting" @tag-click="handleTagClick">
          <template #custom-tag>
            <button
              class="glass-pill-reverse px-5 py-2 rounded-full text-sm font-medium text-slate-300 dark:text-slate-700 flex items-center gap-2 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
              @click="handleNewsSearchClick">
              <span class="material-symbols-outlined text-[18px]">public</span>
              뉴스 검색
            </button>
          </template>
        </SuggestionTags>
      </div>
    </main>
    <TheSideNav active-id="home" />
    <SearchModal v-model="isSearchModalOpen" @search="handleNewsSearch" />
  </div>
</template>
