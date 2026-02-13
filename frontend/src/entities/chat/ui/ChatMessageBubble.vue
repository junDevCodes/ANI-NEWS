<script setup lang="ts">
/**
 * ChatMessageBubble 컴포넌트
 * 사용자/AI 메시지 버블 (참조 기사 + 첨부파일 + TTS + 타임스탬프 포함)
 */
import { renderMarkdownLite } from "@/shared/lib/markdownLite";
import type { ChatAttachment, ChatMessage, ChatReference } from "@/entities/chat";
import { formatFileSize, isImageFile } from "@/shared/lib/fileValidation";
import { useSpeechSynthesis } from "@/shared/lib/hooks/useSpeechSynthesis";
import Icon from "@/shared/ui/Icon.vue";
import { computed } from "vue";
import ChatReferenceCard from "./ChatReferenceCard.vue";

// ============================================
// Props 정의
// ============================================

interface Props {
  /** 채팅 메시지 */
  message: ChatMessage;
  /** 스트리밍 중 여부 */
  isStreaming?: boolean;
  /** 스트리밍 중 참조 기사 */
  references?: ChatReference[];
}

const props = withDefaults(defineProps<Props>(), {
  isStreaming: false,
  references: () => [],
});

// ============================================
// TTS
// ============================================

const { isSupported: ttsSupported, isSpeaking, toggle: toggleTTS } = useSpeechSynthesis();

// ============================================
// Computed
// ============================================

/** 사용자 메시지 여부 */
const isUser = computed(() => props.message.role === "user");

const messageReferences = computed<ChatReference[]>(() => {
  if (props.references.length > 0) {
    return props.references;
  }
  return props.message.references ?? [];
});

/** 메시지 첨부파일 */
const messageAttachments = computed<ChatAttachment[]>(
  () => props.message.attachments ?? [],
);

/** 타임스탬프 포맷 */
function formatTime(timestamp: string): string {
  try {
    const date = new Date(timestamp);
    return date.toLocaleTimeString("ko-KR", {
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return "";
  }
}
</script>

<template>
  <div
    :class="['flex gap-3', isUser ? 'justify-end' : 'justify-start']"
    role="listitem"
  >
    <!-- AI 아바타 -->
    <div
      v-if="!isUser"
      class="shrink-0 w-8 h-8 rounded-full bg-primary/10 flex items-center justify-center mt-0.5"
    >
      <Icon name="smart_toy" class="text-lg text-primary" />
    </div>

    <!-- 메시지 본문 -->
    <div :class="['min-w-0', isUser ? 'max-w-[80%]' : 'max-w-[85%] flex-1']">
      <!-- 첨부파일 표시 (사용자 메시지) -->
      <div
        v-if="isUser && messageAttachments.length > 0"
        class="flex flex-wrap gap-1.5 mb-1.5 justify-end"
      >
        <div
          v-for="(att, idx) in messageAttachments"
          :key="idx"
          class="flex items-center gap-1.5 rounded-lg border border-slate-700 dark:border-slate-600 bg-slate-800 dark:bg-slate-700 px-2 py-1 text-xs text-slate-300"
        >
          <!-- 이미지 썸네일 -->
          <img
            v-if="att.thumbnailBase64 && isImageFile(att.mimeType)"
            :src="`data:image/jpeg;base64,${att.thumbnailBase64}`"
            :alt="att.name"
            class="w-6 h-6 rounded object-cover"
          />
          <Icon
            v-else
            :name="att.mimeType === 'application/pdf' ? 'picture_as_pdf' : 'description'"
            class="text-sm"
          />
          <span class="truncate max-w-[100px]">{{ att.name }}</span>
          <span class="text-slate-500 text-[10px]">{{ formatFileSize(att.size) }}</span>
        </div>
      </div>

      <!-- 버블 -->
      <div
        :class="[
          'text-sm leading-relaxed break-words',
          isUser
            ? 'bg-slate-900 dark:bg-white text-white dark:text-slate-900 rounded-2xl rounded-br-md px-5 py-3'
            : 'glass-card rounded-2xl rounded-bl-md px-5 py-4',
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

      <!-- AI 메시지 하단 액션 (TTS 버튼) -->
      <div
        v-if="!isUser && !isStreaming && ttsSupported"
        class="flex items-center gap-1 mt-1"
      >
      <button
      type="button"
      :class="[
        'p-1 rounded-md text-xs transition-colors flex items-center gap-1',
        isSpeaking
        ? 'text-primary bg-primary/10'
        : 'text-slate-400 hover:text-slate-600 dark:hover:text-slate-300',
      ]"
          :aria-label="isSpeaking ? '읽기 중지' : '음성으로 읽기'"
          @click="toggleTTS(message.content)"
          >
          <Icon
          :name="isSpeaking ? 'volume_up' : 'volume_down'"
          class="text-base"
          />
          <span class="text-xs">듣기</span>
        </button>
      </div>

      <!-- 참조 기사 목록 -->
      <div v-if="messageReferences.length > 0" class="mt-2.5 space-y-1.5">
        <ChatReferenceCard
          v-for="(ref, idx) in messageReferences"
          :key="idx"
          :reference="ref"
        />
      </div>

      <!-- 타임스탬프 -->
      <p
        :class="[
          'text-[10px] text-slate-400 dark:text-slate-500 mt-1.5',
          isUser ? 'text-right' : 'text-left',
        ]"
      >
        {{ formatTime(message.timestamp) }}
      </p>
    </div>
  </div>
</template>
