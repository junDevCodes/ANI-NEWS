<script setup lang="ts">
import { ChatMessageBubble } from "@/entities/chat";
import type { ChatMessage, ChatReference, PipelineStatus } from "@/entities/chat";
import { computed, nextTick, ref, watch } from "vue";

interface Props {
  messages: ChatMessage[];
  streamingContent?: string;
  streamingReferences?: ChatReference[];
  isStreaming?: boolean;
  isLoading?: boolean;
  pipelineStatus?: PipelineStatus;
}

const props = withDefaults(defineProps<Props>(), {
  streamingContent: "",
  streamingReferences: () => [],
  isStreaming: false,
  isLoading: false,
  pipelineStatus: () => ({ step: "idle" as const }),
});

const containerRef = ref<HTMLElement | null>(null);

const waitingText = computed(() => {
  switch (props.pipelineStatus.step) {
    case "intent_analysis":
      return "질문 의도를 분석하고 있어요...";
    case "searching":
      return "관련 뉴스를 찾고 있어요...";
    case "articles_found":
      if (
        typeof props.pipelineStatus.count === "number" &&
        props.pipelineStatus.count > 0
      ) {
        return `관련 뉴스를 ${props.pipelineStatus.count}건 찾았어요. 답변을 정리하고 있어요...`;
      }
      return "관련 뉴스를 찾았어요. 답변을 정리하고 있어요...";
    case "generating":
      return "답변을 정리하고 있어요...";
    default:
      return "답변을 준비하고 있어요...";
  }
});

const showPendingBubble = computed(
  () => props.isLoading || (props.isStreaming && !props.streamingContent),
);

function isNearBottom(): boolean {
  const el = containerRef.value;
  if (!el) return true;
  return el.scrollHeight - el.scrollTop - el.clientHeight < 50;
}

function scrollToBottom(): void {
  const el = containerRef.value;
  if (!el) return;
  el.scrollTo({ top: el.scrollHeight, behavior: "smooth" });
}

watch(
  [
    () => props.messages.length,
    () => props.streamingContent,
    () => props.isLoading,
    () => props.pipelineStatus.step,
  ],
  async () => {
    if (isNearBottom()) {
      await nextTick();
      scrollToBottom();
    }
  },
);

defineExpose({ scrollToBottom });
</script>

<template>
  <div
    ref="containerRef"
    class="flex-1 overflow-y-auto px-4 py-6 space-y-6"
    role="list"
    aria-label="채팅 메시지"
  >
    <ChatMessageBubble v-for="msg in messages" :key="msg.id" :message="msg" />

    <div
      v-if="showPendingBubble"
      class="flex gap-3 max-w-full justify-start"
      role="status"
      aria-live="polite"
    >
      <div
        class="shrink-0 w-8 h-8 rounded-full bg-primary/10 flex items-center justify-center mt-1"
      >
        <span class="material-symbols-outlined text-lg text-primary">
          smart_toy
        </span>
      </div>

      <div class="max-w-[75%] min-w-[220px]">
        <div class="glass-card rounded-2xl rounded-bl-md px-4 py-3">
          <p class="text-sm text-slate-600 dark:text-slate-300">
            {{ waitingText }}
          </p>
          <div class="mt-2 flex items-center gap-1.5">
            <span class="w-1.5 h-1.5 rounded-full bg-primary/80 animate-pulse" />
            <span
              class="w-1.5 h-1.5 rounded-full bg-primary/80 animate-pulse [animation-delay:150ms]"
            />
            <span
              class="w-1.5 h-1.5 rounded-full bg-primary/80 animate-pulse [animation-delay:300ms]"
            />
          </div>
        </div>
      </div>
    </div>

    <ChatMessageBubble
      v-if="isStreaming && streamingContent"
      :message="{
        id: 'streaming',
        role: 'assistant',
        content: streamingContent,
        timestamp: new Date().toISOString(),
      }"
      :is-streaming="true"
      :references="streamingReferences"
    />
  </div>
</template>
