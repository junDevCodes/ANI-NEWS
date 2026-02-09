<script setup lang="ts">
/**
 * ChatPage 뷰
 * AI 채팅 전용 페이지 (세션 사이드바 + 메시지 목록 + 입력창)
 */
import { useRouter } from 'vue-router'
import { useChat } from '@/composables/useChat'
import { TheHeader, TheSideNav } from '@/components/layout'
import {
  ChatSessionSidebar,
  ChatMessageList,
  ChatInput,
  ChatEmptyState
} from '@/components/chat'
import type { NavItem } from '@/types'

// ============================================
// 라우터
// ============================================

const router = useRouter()

// ============================================
// 채팅 Composable
// ============================================

const {
  isMobileSidebarOpen,
  inputMessage,
  messages,
  sessions,
  currentSessionId,
  streamingContent,
  streamingReferences,
  isLoading,
  isStreaming,
  isSessionsLoading,
  error,
  hasMessages,
  isBusy,
  suggestionTags,
  handleSend,
  handleTagClick,
  handleSelectSession,
  handleDeleteSession,
  handleNewChat,
  toggleMobileSidebar,
  closeMobileSidebar
} = useChat()

// ============================================
// 헤더 핸들러
// ============================================

function handleLogoClick(): void {
  router.push('/')
}

function handleNotificationClick(): void {
  // 알림 패널 (향후 구현)
}

function handleSettingsClick(): void {
  router.push('/settings')
}

function handleProfileClick(): void {
  router.push('/history')
}

function handleNavigate(item: NavItem): void {
  if (item.to) {
    router.push(item.to)
  }
}
</script>

<template>
  <div class="mesh-bg font-sans text-slate-900 dark:text-slate-100 min-h-screen flex flex-col transition-colors duration-150 overflow-x-hidden">
    <!-- 헤더 -->
    <TheHeader
      @logo-click="handleLogoClick"
      @notification-click="handleNotificationClick"
      @settings-click="handleSettingsClick"
      @profile-click="handleProfileClick"
    />

    <!-- 사이드 네비게이션 -->
    <TheSideNav active-id="" @navigate="handleNavigate" />

    <!-- 메인 영역 -->
    <main class="flex-1 flex pt-14 pb-14 lg:pb-0">
      <!-- 세션 사이드바 (데스크톱: 좌측 고정, 모바일: 드로어) -->
      <ChatSessionSidebar
        :sessions="sessions"
        :current-session-id="currentSessionId"
        :is-loading="isSessionsLoading"
        :is-open="isMobileSidebarOpen"
        @select-session="handleSelectSession"
        @new-chat="handleNewChat"
        @delete-session="handleDeleteSession"
        @close="closeMobileSidebar"
      />

      <!-- 대화 영역 -->
      <div class="flex-1 flex flex-col min-w-0">
        <!-- 모바일 헤더 (lg 이하에서만 표시) -->
        <div class="lg:hidden flex items-center justify-between px-4 py-2 border-b border-slate-200 dark:border-slate-800">
          <button
            type="button"
            class="p-2 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
            aria-label="대화 목록 열기"
            @click="toggleMobileSidebar"
          >
            <span class="material-symbols-outlined text-xl text-slate-600 dark:text-slate-400">
              menu
            </span>
          </button>

          <span class="text-sm font-medium text-slate-700 dark:text-slate-300">
            AI 채팅
          </span>

          <button
            type="button"
            class="p-2 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
            aria-label="새 대화 시작"
            @click="handleNewChat"
          >
            <span class="material-symbols-outlined text-xl text-slate-600 dark:text-slate-400">
              edit_square
            </span>
          </button>
        </div>

        <!-- 에러 배너 -->
        <div
          v-if="error"
          class="mx-4 mt-2 px-4 py-3 rounded-xl bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 text-sm text-red-600 dark:text-red-400 flex items-center gap-2"
        >
          <span class="material-symbols-outlined text-lg">error</span>
          {{ error }}
        </div>

        <!-- 로딩 상태 -->
        <div
          v-if="isLoading && !hasMessages && !isStreaming"
          class="flex-1 flex items-center justify-center"
        >
          <div class="flex flex-col items-center gap-3">
            <div class="w-8 h-8 border-2 border-primary border-t-transparent rounded-full animate-spin" />
            <p class="text-sm text-slate-500">응답을 기다리는 중입니다...</p>
          </div>
        </div>

        <!-- 빈 상태 (대화 없을 때) -->
        <ChatEmptyState
          v-else-if="!hasMessages && !isStreaming"
          :suggestion-tags="suggestionTags"
          :disabled="isBusy"
          @tag-click="handleTagClick"
        />

        <!-- 메시지 목록 -->
        <ChatMessageList
          v-else
          :messages="messages"
          :streaming-content="streamingContent"
          :streaming-references="streamingReferences"
          :is-streaming="isStreaming"
        />

        <!-- 입력창 (하단 고정) -->
        <ChatInput
          v-model="inputMessage"
          :is-loading="isLoading"
          :disabled="isBusy"
          @submit="handleSend"
        />
      </div>
    </main>
  </div>
</template>
