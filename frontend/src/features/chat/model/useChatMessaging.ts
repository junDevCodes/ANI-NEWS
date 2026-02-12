import { useChatStore } from "@/entities/chat/model/chatStore";
import { SUGGESTION_TAGS } from "@/features/search/model/searchStore";
import type { SuggestionTag } from "@/entities/search/model/types";
import { computed } from "vue";

export function useChatMessaging() {
  const chatStore = useChatStore();

  const inputMessage = computed({
    get: () => chatStore.inputMessage,
    set: (value: string) => {
      chatStore.inputMessage = value;
    },
  });

  const messages = computed(() => chatStore.messages);
  const streamingContent = computed(() => chatStore.streamingContent);
  const streamingReferences = computed(() => chatStore.streamingReferences);
  const isLoading = computed(() => chatStore.isLoading);
  const isStreaming = computed(() => chatStore.isStreaming);
  const pipelineStatus = computed(() => chatStore.pipelineStatus);
  const error = computed(() => chatStore.error);
  const canSend = computed(() => chatStore.canSend);
  const hasMessages = computed(() => chatStore.hasMessages);
  const isBusy = computed(() => chatStore.isBusy);
  const suggestionTags: SuggestionTag[] = SUGGESTION_TAGS;

  async function handleSend(): Promise<void> {
    if (!canSend.value) return;
    await chatStore.sendMessage();
  }

  async function handleTagClick(tag: SuggestionTag): Promise<void> {
    chatStore.inputMessage = tag.label;
    await chatStore.sendMessage();
  }

  return {
    inputMessage,
    messages,
    streamingContent,
    streamingReferences,
    isLoading,
    isStreaming,
    pipelineStatus,
    error,
    canSend,
    hasMessages,
    isBusy,
    suggestionTags,
    handleSend,
    handleTagClick,
  };
}
