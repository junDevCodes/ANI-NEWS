<script setup lang="ts">
/**
 * ChatPage 뷰
 * AI 채팅 전용 페이지 (세션 사이드바 + 메시지 목록 + 입력창)
 */
import type { ChatSession } from "@/entities/chat";
import { useChatStore } from "@/entities/chat/model/chatStore";
import {
  useChatBootstrap,
  useChatMessaging,
  useChatSessions,
  useChatUI,
} from "@/features/chat";
import { Icon, TheHeader, TheSideNav } from "@/shared/ui";
import { ChatInput } from "@/widgets/chat-input";
import { ChatMessageList } from "@/widgets/chat-message-list";
import { ChatSessionSidebar } from "@/widgets/chat-session-sidebar";
import { onBeforeUnmount, onMounted, watch } from "vue";
import { onBeforeRouteLeave, useRoute, useRouter } from "vue-router";
import ChatEmptyState from "./ChatEmptyState.vue";

interface Props {
  id?: string;
}

const props = defineProps<Props>();
const route = useRoute();
const router = useRouter();
const chatStore = useChatStore();

// ============================================
// 채팅 Composable
// ============================================

const { isMobileSidebarOpen, toggleMobileSidebar, closeMobileSidebar } =
  useChatUI();

const {
  sessions,
  currentSessionId,
  isSessionsLoading,
  handleDeleteSession,
} = useChatSessions();

const {
  inputMessage,
  messages,
  streamingContent,
  streamingReferences,
  isLoading,
  isStreaming,
  pipelineStatus,
  error,
  hasMessages,
  isBusy,
  suggestionTags,
  // 첨부파일
  attachments,
  handleAddFiles,
  handleRemoveFile,
  // 음성 인식
  isSttSupported,
  isListening,
  handleToggleMic,
  // 전송
  handleSend,
  handleTagClick,
} = useChatMessaging();

useChatBootstrap(); // Initialize bootstrap logic

function parseSessionId(rawId: string | undefined): number | null {
  if (!rawId) {
    return null;
  }

  const parsed = Number(rawId);
  if (!Number.isInteger(parsed) || parsed <= 0) {
    return null;
  }

  return parsed;
}

async function syncSessionByRouteId(rawId: string | undefined): Promise<void> {
  const sessionId = parseSessionId(rawId);
  const bootstrapQuery =
    typeof route.query.q === "string" ? route.query.q.trim() : "";

  if (rawId && sessionId === null) {
    await router.replace("/chat");
    return;
  }

  if (sessionId === null) {
    // 메인 검색어(q)로 부트스트랩 중이면 ChatBootstrap이 상태를 관리한다.
    if (bootstrapQuery.length > 0) {
      return;
    }

    if (chatStore.currentSessionId !== null || chatStore.messages.length > 0) {
      chatStore.startNewChat();
    }
    return;
  }

  if (
    chatStore.currentSessionId === sessionId &&
    chatStore.messages.length > 0
  ) {
    return;
  }

  await chatStore.loadSession(sessionId);
}

async function handleSidebarSessionSelect(session: ChatSession): Promise<void> {
  if (route.params.id === String(session.id)) {
    closeMobileSidebar();
    return;
  }

  await router.push(`/chat/${session.id}`);
  closeMobileSidebar();
}

async function handleSidebarNewChat(): Promise<void> {
  const hasRouteSessionId = typeof route.params.id === "string";
  await router.push("/chat");

  if (!hasRouteSessionId) {
    chatStore.startNewChat();
  }
  closeMobileSidebar();
}

async function handleSidebarSessionDelete(session: ChatSession): Promise<void> {
  const isDeletingOpenedSession =
    route.params.id === String(session.id) &&
    chatStore.currentSessionId === session.id;

  await handleDeleteSession(session);

  if (isDeletingOpenedSession) {
    await router.replace("/chat");
  }
}

onMounted(() => {
  void syncSessionByRouteId(props.id);
});

// 응답 대기/스트리밍 중 페이지 이탈 방지
onBeforeRouteLeave(() => {
  if (chatStore.isStreaming || chatStore.isLoading) {
    const confirmed = window.confirm(
      "AI가 응답을 생성하고 있습니다. 나가면 응답이 중단될 수 있습니다.\n정말 나가시겠습니까?"
    );
    if (!confirmed) return false;
  }
});

onBeforeUnmount(() => {
  // 스트리밍 또는 로딩(스트리밍 직전) 중 페이지 이동 시 SSE 연결을 종료
  // 백엔드는 연결 끊김을 감지하여 백그라운드에서 응답을 완성한다
  if (chatStore.isStreaming || chatStore.isLoading) {
    chatStore.abort();
    // 재진입 시 syncSessionByRouteId가 loadSession()을 호출하도록
    // stale 상태를 초기화한다 (백그라운드 완성된 응답을 DB에서 로드)
    chatStore.streamingContent = "";
    chatStore.streamingReferences = [];
    chatStore.messages = [];
  }
});

watch(
  () => route.params.id,
  (nextId) => {
    const rawId = typeof nextId === "string" ? nextId : undefined;
    void syncSessionByRouteId(rawId);
  },
);

watch(
  () => chatStore.currentSessionId,
  (newSessionId) => {
    // 새 채팅(URL에 ID 없음) 상태에서 세션 ID가 생성되면 해당 URL로 이동
    if (!route.params.id && newSessionId) {
      void router.replace(`/chat/${newSessionId}`);
    }
  }
);

</script>

<template>
  <div
    class="mesh-bg font-sans text-slate-900 dark:text-slate-100 h-screen flex flex-col transition-colors duration-150 overflow-y-hidden"
  >
    <!-- 헤더 -->
    <TheHeader />

    <!-- 메인 영역 -->
    <main class="flex-1 flex overflow-y-auto lg:pl-20">
      <!-- 세션 사이드바 (데스크톱: 좌측 고정, 모바일: 드로어) -->
      <ChatSessionSidebar
        :sessions="sessions"
        :current-session-id="currentSessionId"
        :is-loading="isSessionsLoading"
        :is-open="isMobileSidebarOpen"
        @select-session="handleSidebarSessionSelect"
        @new-chat="handleSidebarNewChat"
        @delete-session="handleSidebarSessionDelete"
        @close="closeMobileSidebar"
      />

      <!-- 대화 영역 -->
      <div class="flex-1 flex flex-col min-w-0">
        <!-- 모바일 헤더 (lg 이하에서만 표시) -->
        <div
          class="lg:hidden flex items-center justify-between px-4 py-2 border-b border-slate-200 dark:border-slate-800"
        >
          <button
            type="button"
            class="p-2 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
            aria-label="대화 목록 열기"
            @click="toggleMobileSidebar"
          >
            <Icon name="menu" class="text-xl text-slate-600 dark:text-slate-400" />
          </button>

          <span class="text-sm font-medium text-slate-700 dark:text-slate-300">
            AI 채팅
          </span>

          <button
            type="button"
            class="p-2 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
            aria-label="새 대화 시작"
            @click="handleSidebarNewChat"
          >
            <Icon
              name="edit_square"
              class="text-xl text-slate-600 dark:text-slate-400"
            />
          </button>
        </div>

        <!-- 에러 배너 -->
        <div
          v-if="error"
          class="mx-4 mt-2 px-4 py-3 rounded-xl bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 text-sm text-red-600 dark:text-red-400 flex items-center gap-2"
        >
          <Icon name="error" class="text-lg" />
          {{ error }}
        </div>

        <!-- 로딩 상태 -->
        <div
          v-if="isLoading && !hasMessages && !isStreaming"
          class="flex-1 flex items-center justify-center"
        >
          <div class="flex flex-col items-center gap-3">
            <div
              class="w-8 h-8 border-2 border-primary border-t-transparent rounded-full animate-spin"
            />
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
          :is-loading="isLoading"
          :pipeline-status="pipelineStatus"
        />

        <!-- 입력창 (하단 고정) -->
        <ChatInput
          v-model="inputMessage"
          :is-loading="isLoading"
          :disabled="isBusy"
          :attachments="attachments"
          :is-listening="isListening"
          :is-stt-supported="isSttSupported"
          @submit="handleSend"
          @add-files="handleAddFiles"
          @remove-file="handleRemoveFile"
          @toggle-mic="handleToggleMic"
        />
      </div>
    </main>

    <!-- 사이드 네비게이션 -->
    <TheSideNav active-id="chat" />
  </div>
</template>
