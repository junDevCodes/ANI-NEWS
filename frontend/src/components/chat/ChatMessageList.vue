<script setup lang="ts">
/**
 * ChatMessageList 컴포넌트
 * 메시지 목록 (자동 스크롤 포함)
 */
import { ref, watch, nextTick } from 'vue'
import type { ChatMessage, ChatReference } from '@/types'
import ChatMessageBubble from './ChatMessageBubble.vue'

// ============================================
// Props 정의
// ============================================

interface Props {
  /** 메시지 목록 */
  messages: ChatMessage[]
  /** 스트리밍 중인 콘텐츠 */
  streamingContent?: string
  /** 스트리밍 중 참조 기사 */
  streamingReferences?: ChatReference[]
  /** 스트리밍 상태 */
  isStreaming?: boolean
}

const props = withDefaults(defineProps<Props>(), {
  streamingContent: '',
  streamingReferences: () => [],
  isStreaming: false
})

// ============================================
// Local State
// ============================================

/** 스크롤 컨테이너 참조 */
const containerRef = ref<HTMLElement | null>(null)

// ============================================
// 자동 스크롤 로직
// ============================================

/** 하단 근처인지 확인 (50px 이내) */
function isNearBottom(): boolean {
  const el = containerRef.value
  if (!el) return true
  return el.scrollHeight - el.scrollTop - el.clientHeight < 50
}

/** 하단으로 부드럽게 스크롤 */
function scrollToBottom(): void {
  const el = containerRef.value
  if (!el) return
  el.scrollTo({ top: el.scrollHeight, behavior: 'smooth' })
}

// 메시지 추가 또는 스트리밍 시 자동 스크롤
watch(
  [() => props.messages.length, () => props.streamingContent],
  async () => {
    if (isNearBottom()) {
      await nextTick()
      scrollToBottom()
    }
  }
)

// ============================================
// Expose
// ============================================

defineExpose({ scrollToBottom })
</script>

<template>
  <div
    ref="containerRef"
    class="flex-1 overflow-y-auto px-4 py-6 space-y-6"
    role="list"
    aria-label="대화 메시지"
  >
    <!-- 기존 메시지 버블 -->
    <ChatMessageBubble
      v-for="msg in messages"
      :key="msg.id"
      :message="msg"
    />

    <!-- 스트리밍 중인 AI 응답 (임시 버블) -->
    <ChatMessageBubble
      v-if="isStreaming && streamingContent"
      :message="{
        id: 'streaming',
        role: 'assistant',
        content: streamingContent,
        timestamp: new Date().toISOString()
      }"
      :is-streaming="true"
      :references="streamingReferences"
    />
  </div>
</template>
