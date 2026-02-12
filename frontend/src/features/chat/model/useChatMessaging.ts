/**
 * 채팅 메시징 Composable
 * 텍스트 전용 + 멀티모달(첨부파일) 전송을 통합한다.
 */
import { useChatStore } from "@/entities/chat/model/chatStore";
import { useChatAttachments } from "@/features/chat/model/useChatAttachments";
import { useSpeechRecognition } from "@/shared/lib/hooks/useSpeechRecognition";
import { SUGGESTION_TAGS } from "@/features/search/model/searchStore";
import type { SuggestionTag } from "@/entities/search/model/types";
import { computed, watch } from "vue";

export function useChatMessaging() {
  const chatStore = useChatStore();

  // 첨부파일 상태
  const {
    attachments,
    hasAttachments,
    addFiles,
    removeFile,
    clearAttachments,
    getValidFiles,
  } = useChatAttachments();

  // 음성 인식 (STT)
  const {
    isSupported: isSttSupported,
    isListening,
    transcript,
    toggleListening,
    stopListening,
  } = useSpeechRecognition();

  // STT 결과를 입력창에 반영
  watch(transcript, (text) => {
    if (text) {
      chatStore.inputMessage = text;
    }
  });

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
  const hasMessages = computed(() => chatStore.hasMessages);
  const isBusy = computed(() => chatStore.isBusy);
  const suggestionTags: SuggestionTag[] = SUGGESTION_TAGS;

  /** 전송 가능 여부 (텍스트 OR 첨부파일) */
  const canSend = computed(
    () =>
      (chatStore.inputMessage.trim().length > 0 || hasAttachments.value) &&
      !chatStore.isLoading &&
      !chatStore.isStreaming,
  );

  /** 전송 핸들러: 파일 있으면 멀티모달, 없으면 텍스트 전용 */
  async function handleSend(): Promise<void> {
    if (!canSend.value) return;

    // STT 진행 중이면 중지
    stopListening();

    const validFiles = getValidFiles();

    if (validFiles.length > 0) {
      await chatStore.sendMessageWithFiles(chatStore.inputMessage, validFiles);
      clearAttachments();
    } else {
      await chatStore.sendMessage();
    }
  }

  /** 파일 추가 핸들러 (ChatInput에서 호출) */
  function handleAddFiles(files: File[]): void {
    addFiles(files);
  }

  /** 파일 제거 핸들러 */
  function handleRemoveFile(id: string): void {
    removeFile(id);
  }

  /** 마이크 토글 핸들러 */
  function handleToggleMic(): void {
    toggleListening();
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
    // 첨부파일
    attachments,
    hasAttachments,
    handleAddFiles,
    handleRemoveFile,
    // 음성 인식
    isSttSupported,
    isListening,
    handleToggleMic,
    // 전송
    handleSend,
    handleTagClick,
  };
}
