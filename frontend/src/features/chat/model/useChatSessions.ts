import { useChatStore } from "@/entities/chat/model/chatStore";
import type { ChatSession } from "@/entities/chat/model/types";
import { computed } from "vue";

export function useChatSessions() {
  const chatStore = useChatStore();

  const sessions = computed(() => chatStore.sessions);
  const currentSessionId = computed(() => chatStore.currentSessionId);
  const isSessionsLoading = computed(() => chatStore.isSessionsLoading);

  async function handleSelectSession(session: ChatSession): Promise<void> {
    await chatStore.loadSession(session.id);
  }

  async function handleDeleteSession(session: ChatSession): Promise<void> {
    await chatStore.removeSession(session.id);
  }

  function handleNewChat(): void {
    chatStore.startNewChat();
  }

  return {
    sessions,
    currentSessionId,
    isSessionsLoading,
    handleSelectSession,
    handleDeleteSession,
    handleNewChat,
  };
}
