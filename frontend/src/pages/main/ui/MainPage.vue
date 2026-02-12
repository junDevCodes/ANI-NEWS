<script setup lang="ts">
import { SUGGESTION_TAGS } from "@/features/search/model/searchStore";
import type { SuggestionTag } from "@/entities/search/model/types";
import { useSpeechRecognition } from "@/shared/lib/hooks/useSpeechRecognition";
import { logInfo } from "@/shared/lib/logger";
import { SuggestionTags, TheHeader, TheSideNav } from "@/shared/ui";
import { ref, watch } from "vue";
import { useRouter } from "vue-router";
import HeroSection from "./HeroSection.vue";
import SearchBox from "./SearchBox.vue";

const router = useRouter();
const searchQuery = ref("");
const isSubmitting = ref(false);
const searchBoxRef = ref<InstanceType<typeof SearchBox> | null>(null);

// ============================================
// 음성 인식 (STT)
// ============================================

const {
  isSupported: isSttSupported,
  isListening,
  transcript,
  toggleListening,
  stopListening,
} = useSpeechRecognition();

// STT 결과를 검색어에 반영
watch(transcript, (text) => {
  if (text) {
    searchQuery.value = text;
  }
});

// ============================================
// 핸들러
// ============================================

function handleNotificationClick(): void {
  logInfo("알림 패널 요청");
}

async function handleSearch(): Promise<void> {
  const normalized = searchQuery.value.trim();
  if (!normalized) {
    return;
  }

  // STT 진행 중이면 중지
  stopListening();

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

/** 첨부 버튼 클릭 → /chat 페이지로 이동 (파일 첨부는 채팅에서 지원) */
async function handleAttachClick(): Promise<void> {
  await router.push({ name: "Chat" });
}

/** 마이크 버튼 클릭 → STT 토글 */
function handleVoiceClick(): void {
  toggleListening();
}

async function handleTagClick(tag: SuggestionTag): Promise<void> {
  searchQuery.value = tag.label;
  await handleSearch();
}
</script>

<template>
  <div
    class="mesh-bg font-sans text-slate-900 dark:text-slate-100 h-screen flex flex-col transition-colors duration-150 overflow-y-hidden"
  >
    <TheHeader @notification-click="handleNotificationClick" />

    <main
      class="flex-1 flex flex-col items-center justify-center px-4 sm:px-6 pt-14 pb-8 relative"
    >
      <div class="w-full max-w-[840px] flex flex-col items-center">
        <HeroSection />
        <SearchBox
          ref="searchBoxRef"
          v-model="searchQuery"
          :is-loading="isSubmitting"
          :disabled="isSubmitting"
          :is-listening="isListening"
          :is-stt-supported="isSttSupported"
          @submit="handleSearch"
          @attach-click="handleAttachClick"
          @voice-click="handleVoiceClick"
        />
        <SuggestionTags
          :tags="SUGGESTION_TAGS"
          :disabled="isSubmitting"
          @tag-click="handleTagClick"
        />
      </div>
    </main>
    <TheSideNav active-id="home" />
  </div>
</template>
