<script setup lang="ts">
/**
 * ChatMessageBubble 컴포넌트
 * 사용자/AI 메시지 버블 (참조 기사 + 타임스탬프 포함)
 */
import type { ChatMessage, ChatReference } from '@/types'
import { computed } from 'vue'
import { renderMarkdownLite } from '@/utils/markdownLite'
import ChatReferenceCard from './ChatReferenceCard.vue'

// ============================================
// Props 정의
// ============================================

interface Props {
  /** 채팅 메시지 */
  message: ChatMessage
  /** 스트리밍 중 여부 */
  isStreaming?: boolean
  /** 스트리밍 중 참조 기사 */
  references?: ChatReference[]
}

const props = withDefaults(defineProps<Props>(), {
  isStreaming: false,
  references: () => []
})

// ============================================
// Computed
// ============================================

/** 사용자 메시지 여부 */
const isUser = computed(() => props.message.role === 'user')

const messageReferences = computed<ChatReference[]>(() => {
  if (props.references.length > 0) {
    return props.references
  }
  return props.message.references ?? []
})

/** 타임스탬프 포맷 */
function formatTime(timestamp: string): string {
  try {
    const date = new Date(timestamp)
    return date.toLocaleTimeString('ko-KR', { hour: '2-digit', minute: '2-digit' })
  } catch {
    return ''
  }
}
</script>

<template>
  <div
    :class="[
      'flex gap-3 max-w-full',
      isUser ? 'justify-end' : 'justify-start'
    ]"
    role="listitem"
  >
    <!-- AI 아바타 -->
    <div
      v-if="!isUser"
      class="shrink-0 w-8 h-8 rounded-full bg-primary/10 flex items-center justify-center mt-1"
    >
      <span class="material-symbols-outlined text-lg text-primary">
        smart_toy
      </span>
    </div>

    <!-- 메시지 본문 -->
    <div
      :class="[
        'max-w-[75%] min-w-0',
        isUser ? 'order-1' : ''
      ]"
    >
      <!-- 버블 -->
      <div
        :class="[
          'px-4 py-3 text-sm leading-relaxed break-words',
          isUser
            ? 'bg-slate-900 dark:bg-white text-white dark:text-slate-900 rounded-2xl rounded-br-md'
            : 'glass-card rounded-2xl rounded-bl-md'
        ]"
      >
        <!-- 사용자 메시지: 일반 텍스트 -->
        <template v-if="isUser">
          <p class="whitespace-pre-wrap">{{ message.content }}</p>
        </template>

        <!-- AI 메시지: 마크다운 렌더링 -->
        <template v-else>
          <!-- eslint-disable-next-line vue/no-v-html -->
          <div
            class="chat-markdown"
            v-html="renderMarkdownLite(message.content)"
          />

          <!-- 스트리밍 커서 -->
          <span
            v-if="isStreaming"
            class="inline-block w-0.5 h-4 bg-primary animate-pulse ml-0.5 align-middle"
          />
        </template>
      </div>

      <!-- 참조 기사 목록 -->
      <div
        v-if="messageReferences.length > 0"
        class="mt-2 space-y-1.5"
      >
        <ChatReferenceCard
          v-for="(ref, idx) in messageReferences"
          :key="idx"
          :reference="ref"
        />
      </div>

      <!-- 타임스탬프 -->
      <p
        :class="[
          'text-[10px] text-slate-400 dark:text-slate-500 mt-1',
          isUser ? 'text-right' : 'text-left'
        ]"
      >
        {{ formatTime(message.timestamp) }}
      </p>
    </div>
  </div>
</template>
