<script setup lang="ts">
/**
 * ChatSessionSidebar 컴포넌트
 * 데스크톱: 좌측 고정 세션 패널
 * 모바일: 오버레이 드로어 (Teleport + Transition)
 */
import { ChatSessionItem } from "@/entities/chat";
import type { ChatSession } from "@/entities/chat";

// ============================================
// Props 정의
// ============================================

interface Props {
  /** 세션 목록 */
  sessions: ChatSession[];
  /** 현재 세션 ID */
  currentSessionId?: number | null;
  /** 로딩 상태 */
  isLoading?: boolean;
  /** 모바일 드로어 열림 여부 */
  isOpen?: boolean;
}

withDefaults(defineProps<Props>(), {
  currentSessionId: null,
  isLoading: false,
  isOpen: false,
});

// ============================================
// Emits 정의
// ============================================

const emit = defineEmits<{
  "select-session": [session: ChatSession];
  "new-chat": [];
  "delete-session": [session: ChatSession];
  close: [];
}>();
</script>

<template>
  <!-- ===== 데스크톱 사이드바 ===== -->
  <aside
    class="hidden lg:flex flex-col w-72 glass-panel rounded-r-xl overflow-hidden shrink-0"
    aria-label="대화 세션 목록"
  >
    <!-- 헤더 -->
    <div class="p-4 border-b border-slate-200 dark:border-slate-800">
      <button
        type="button"
        class="w-full glass-pill px-4 py-2.5 rounded-xl text-sm font-medium text-slate-700 dark:text-slate-300 flex items-center justify-center gap-2"
        @click="emit('new-chat')"
      >
        <span class="material-symbols-outlined text-lg">add</span>
        새 대화
      </button>
    </div>

    <!-- 세션 목록 -->
    <div class="flex-1 overflow-y-auto p-2 space-y-1">
      <!-- 로딩 -->
      <div v-if="isLoading" class="flex items-center justify-center py-8">
        <div
          class="w-5 h-5 border-2 border-primary border-t-transparent rounded-full animate-spin"
        />
      </div>

      <!-- 빈 상태 -->
      <p
        v-else-if="sessions.length === 0"
        class="text-center text-xs text-slate-400 dark:text-slate-500 py-8"
      >
        대화 이력이 없습니다
      </p>

      <!-- 세션 목록 -->
      <template v-else>
        <ChatSessionItem
          v-for="session in sessions"
          :key="session.id"
          :session="session"
          :is-active="session.id === currentSessionId"
          @select="emit('select-session', $event)"
          @delete="emit('delete-session', $event)"
        />
      </template>
    </div>
  </aside>

  <!-- ===== 모바일 드로어 오버레이 ===== -->
  <Teleport to="body">
    <Transition name="sidebar-overlay">
      <div v-if="isOpen" class="fixed inset-0 z-50 lg:hidden">
        <!-- 배경 -->
        <div class="absolute inset-0 bg-black/30" @click="emit('close')" />

        <!-- 드로어 패널 -->
        <Transition name="sidebar-slide">
          <aside
            v-if="isOpen"
            class="absolute left-0 top-0 bottom-0 w-72 glass-panel flex flex-col shadow-xl"
            aria-label="대화 세션 목록"
          >
            <!-- 헤더 -->
            <div
              class="p-4 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between"
            >
              <button
                type="button"
                class="flex-1 glass-pill px-4 py-2.5 rounded-xl text-sm font-medium text-slate-700 dark:text-slate-300 flex items-center justify-center gap-2"
                @click="emit('new-chat')"
              >
                <span class="material-symbols-outlined text-lg">add</span>
                새 대화
              </button>
              <button
                type="button"
                class="ml-2 p-2 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
                aria-label="사이드바 닫기"
                @click="emit('close')"
              >
                <span class="material-symbols-outlined text-lg text-slate-500"
                  >close</span
                >
              </button>
            </div>

            <!-- 세션 목록 -->
            <div class="flex-1 overflow-y-auto p-2 space-y-1">
              <div
                v-if="isLoading"
                class="flex items-center justify-center py-8"
              >
                <div
                  class="w-5 h-5 border-2 border-primary border-t-transparent rounded-full animate-spin"
                />
              </div>

              <p
                v-else-if="sessions.length === 0"
                class="text-center text-xs text-slate-400 dark:text-slate-500 py-8"
              >
                대화 이력이 없습니다
              </p>

              <template v-else>
                <ChatSessionItem
                  v-for="session in sessions"
                  :key="session.id"
                  :session="session"
                  :is-active="session.id === currentSessionId"
                  @select="emit('select-session', $event)"
                  @delete="emit('delete-session', $event)"
                />
              </template>
            </div>
          </aside>
        </Transition>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
/* 오버레이 애니메이션 */
.sidebar-overlay-enter-active,
.sidebar-overlay-leave-active {
  transition: opacity 0.2s ease;
}
.sidebar-overlay-enter-from,
.sidebar-overlay-leave-to {
  opacity: 0;
}

/* 드로어 슬라이드 애니메이션 */
.sidebar-slide-enter-active,
.sidebar-slide-leave-active {
  transition: transform 0.25s ease;
}
.sidebar-slide-enter-from,
.sidebar-slide-leave-to {
  transform: translateX(-100%);
}
</style>
