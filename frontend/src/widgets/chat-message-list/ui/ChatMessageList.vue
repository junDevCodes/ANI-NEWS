<script setup lang="ts">
import { ChatMessageBubble } from "@/entities/chat";
import type { ChatMessage, ChatReference, PipelineStatus } from "@/entities/chat";
import Icon from "@/shared/ui/Icon.vue";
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
    class="flex-1 overflow-y-auto py-6"
    role="list"
    aria-label="채팅 메시지"
  >
    <!-- 중앙 정렬 컨테이너 — 입력창과 동일한 max-w-3xl -->
    <div class="max-w-3xl mx-auto w-full px-5 sm:px-8 space-y-5">
      <ChatMessageBubble v-for="msg in messages" :key="msg.id" :message="msg" />

      <!-- 로딩 대기 버블 -->
      <div
        v-if="showPendingBubble"
        class="flex gap-3 justify-start"
        role="status"
        aria-live="polite"
      >
        <div
          class="shrink-0 w-8 h-8 rounded-full bg-primary/10 flex items-center justify-center mt-0.5"
        >
          <Icon name="smart_toy" class="text-lg text-primary" />
        </div>

        <div class="min-w-[200px] max-w-[85%]">
          <div class="glass-card rounded-2xl rounded-bl-md px-5 py-3.5">
            <p class="text-sm text-slate-600 dark:text-slate-300">
              {{ waitingText }}
            </p>
            <div class="mt-2.5 flex items-center gap-1.5">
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

      <!-- 스트리밍 중 메시지 -->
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
  </div>
</template>
