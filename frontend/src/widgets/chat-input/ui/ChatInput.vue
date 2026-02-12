<script setup lang="ts">
/**
 * ChatInput 컴포넌트
 * 채팅 메시지 입력창 (자동 높이 조절 + 첨부파일 + 음성 입력)
 */
import type { PendingAttachment } from "@/entities/chat/model/types";
import { formatFileSize, isImageFile } from "@/shared/lib/fileValidation";
import Icon from "@/shared/ui/Icon.vue";
import { onMounted, ref, watch } from "vue";

// ============================================
// Props 정의
// ============================================

interface Props {
  /** 현재 입력값 (v-model) */
  modelValue: string;
  /** 플레이스홀더 텍스트 */
  placeholder?: string;
  /** 로딩 상태 */
  isLoading?: boolean;
  /** 비활성화 여부 */
  disabled?: boolean;
  /** 전송 대기 중인 첨부파일 목록 */
  attachments?: PendingAttachment[];
  /** 음성 인식 중 여부 */
  isListening?: boolean;
  /** 음성 인식 지원 여부 */
  isSttSupported?: boolean;
}

const props = withDefaults(defineProps<Props>(), {
  placeholder: "AI에게 질문하세요...",
  isLoading: false,
  disabled: false,
  attachments: () => [],
  isListening: false,
  isSttSupported: false,
});

// ============================================
// Emits 정의
// ============================================

const emit = defineEmits<{
  "update:modelValue": [value: string];
  submit: [];
  "add-files": [files: File[]];
  "remove-file": [id: string];
  "toggle-mic": [];
}>();

// ============================================
// Local State
// ============================================

/** 텍스트 입력 참조 */
const textareaRef = ref<HTMLTextAreaElement | null>(null);
/** 숨겨진 파일 입력 참조 */
const fileInputRef = ref<HTMLInputElement | null>(null);
/** 드래그 오버 상태 */
const isDragOver = ref(false);

// ============================================
// 전송 가능 여부
// ============================================

/** 텍스트 또는 유효한 첨부파일이 있으면 전송 가능 */
function canSubmit(): boolean {
  const hasText = props.modelValue.trim().length > 0;
  const hasValidFiles = props.attachments.some((a) => !a.error);
  return hasText || hasValidFiles;
}

// ============================================
// Methods
// ============================================

/** 입력값 업데이트 핸들러 */
function handleInput(event: Event): void {
  const target = event.target as HTMLTextAreaElement;
  emit("update:modelValue", target.value);
  adjustHeight();
}

/** 엔터키 처리 (Shift+Enter는 줄바꿈) */
function handleKeyDown(event: KeyboardEvent): void {
  if (event.isComposing) return;
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    if (!props.disabled && canSubmit()) {
      emit("submit");
    }
  }
}

/** 텍스트 영역 높이 자동 조절 */
function adjustHeight(): void {
  if (textareaRef.value) {
    textareaRef.value.style.height = "auto";
    const newHeight = Math.min(textareaRef.value.scrollHeight, 200);
    textareaRef.value.style.height = `${newHeight}px`;
  }
}

/** 클립 버튼 클릭 → 파일 선택 다이얼로그 */
function openFileDialog(): void {
  fileInputRef.value?.click();
}

/** 파일 입력 change 핸들러 */
function handleFileSelect(event: Event): void {
  const input = event.target as HTMLInputElement;
  if (input.files && input.files.length > 0) {
    emit("add-files", Array.from(input.files));
  }
  // 같은 파일 재선택 가능하도록 초기화
  input.value = "";
}

/** Ctrl+V 이미지 붙여넣기 핸들러 */
function handlePaste(event: ClipboardEvent): void {
  const items = event.clipboardData?.items;
  if (!items) return;

  const imageFiles: File[] = [];
  for (let i = 0; i < items.length; i++) {
    const item = items[i];
    if (item.type.startsWith("image/")) {
      const file = item.getAsFile();
      if (file) {
        imageFiles.push(file);
      }
    }
  }

  if (imageFiles.length > 0) {
    event.preventDefault();
    emit("add-files", imageFiles);
  }
}

/** 드래그 앤 드롭 핸들러 */
function handleDragOver(event: DragEvent): void {
  event.preventDefault();
  isDragOver.value = true;
}

function handleDragLeave(): void {
  isDragOver.value = false;
}

function handleDrop(event: DragEvent): void {
  event.preventDefault();
  isDragOver.value = false;

  const files = event.dataTransfer?.files;
  if (files && files.length > 0) {
    emit("add-files", Array.from(files));
  }
}

// ============================================
// Lifecycle
// ============================================

watch(
  () => props.modelValue,
  () => {
    adjustHeight();
  },
);

onMounted(() => {
  adjustHeight();
});

// ============================================
// Expose
// ============================================

defineExpose({
  focus: () => textareaRef.value?.focus(),
  clear: () => {
    emit("update:modelValue", "");
    if (textareaRef.value) {
      textareaRef.value.style.height = "auto";
    }
  },
});
</script>

<template>
  <div class="px-5 sm:px-8 pb-4 pt-2">
    <div
      :class="[
        'relative glass-input rounded-2xl p-2 transition-colors duration-150 focus-within:ring-1 focus-within:ring-slate-400/50 dark:focus-within:ring-slate-500/50 max-w-3xl mx-auto',
        isDragOver ? 'ring-2 ring-primary/50 bg-primary/5' : '',
      ]"
      @dragover="handleDragOver"
      @dragleave="handleDragLeave"
      @drop="handleDrop"
    >
      <!-- 첨부파일 미리보기 영역 -->
      <div
        v-if="attachments.length > 0"
        class="flex flex-wrap gap-2 px-2 pt-2 pb-1"
      >
        <div
          v-for="attachment in attachments"
          :key="attachment.id"
          :class="[
            'relative group flex items-center gap-2 rounded-lg border px-2.5 py-1.5 text-xs',
            attachment.error
              ? 'border-red-300 dark:border-red-700 bg-red-50 dark:bg-red-900/20'
              : 'border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800/50',
          ]"
        >
          <!-- 이미지 썸네일 -->
          <img
            v-if="attachment.previewUrl && isImageFile(attachment.mimeType)"
            :src="attachment.previewUrl"
            :alt="attachment.file.name"
            class="w-8 h-8 rounded object-cover"
          />
          <!-- 파일 아이콘 -->
          <Icon
            v-else
            :name="attachment.mimeType === 'application/pdf' ? 'picture_as_pdf' : 'description'"
            class="text-lg text-slate-500 dark:text-slate-400"
          />

          <!-- 파일명 + 크기 -->
          <div class="min-w-0">
            <p class="truncate max-w-[120px] text-slate-700 dark:text-slate-300">
              {{ attachment.file.name }}
            </p>
            <p v-if="attachment.error" class="text-red-500 text-[10px]">
              {{ attachment.error }}
            </p>
            <p v-else class="text-slate-400 text-[10px]">
              {{ formatFileSize(attachment.size) }}
            </p>
          </div>

          <!-- 제거 버튼 -->
          <button
            type="button"
            class="absolute -top-1.5 -right-1.5 w-4 h-4 rounded-full bg-slate-500 dark:bg-slate-400 text-white dark:text-slate-900 flex items-center justify-center opacity-0 group-hover:opacity-100 transition-opacity text-[10px] leading-none"
            aria-label="첨부파일 제거"
            @click="$emit('remove-file', attachment.id)"
          >
            &times;
          </button>
        </div>
      </div>

      <!-- 입력 영역 -->
      <div class="flex items-end gap-2">
        <!-- 파일 첨부 버튼 -->
        <button
          type="button"
          :disabled="disabled"
          class="shrink-0 w-9 h-9 flex items-center justify-center rounded-xl text-slate-500 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors disabled:opacity-30 disabled:cursor-not-allowed mb-0.5"
          aria-label="파일 첨부"
          @click="openFileDialog"
        >
          <Icon name="attach_file" class="text-lg" />
        </button>

        <!-- 숨겨진 파일 입력 -->
        <input
          ref="fileInputRef"
          type="file"
          multiple
          accept="image/jpeg,image/png,image/gif,image/webp,application/pdf,text/plain,text/csv,text/markdown,application/json"
          class="hidden"
          @change="handleFileSelect"
        />

        <!-- 텍스트 입력 -->
        <textarea
          ref="textareaRef"
          :value="modelValue"
          :placeholder="placeholder"
          :disabled="disabled"
          rows="1"
          class="flex-1 bg-transparent border-none focus:ring-0 text-sm md:text-base py-2.5 px-1 text-slate-900 dark:text-white placeholder:text-slate-400 dark:placeholder:text-slate-600 resize-none min-h-[40px] disabled:opacity-50"
          @input="handleInput"
          @keydown="handleKeyDown"
          @paste="handlePaste"
        />

        <!-- 마이크 버튼 (STT 지원 시) -->
        <button
          v-if="isSttSupported"
          type="button"
          :disabled="disabled"
          :class="[
            'shrink-0 w-9 h-9 flex items-center justify-center rounded-xl transition-colors disabled:opacity-30 disabled:cursor-not-allowed mb-0.5',
            isListening
              ? 'bg-red-500 text-white animate-pulse'
              : 'text-slate-500 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800',
          ]"
          :aria-label="isListening ? '음성 인식 중지' : '음성 입력'"
          @click="$emit('toggle-mic')"
        >
          <Icon :name="isListening ? 'mic' : 'mic_none'" class="text-lg" />
        </button>

        <!-- 전송 버튼 -->
        <button
          type="button"
          :disabled="disabled || !canSubmit()"
          class="shrink-0 w-9 h-9 flex items-center justify-center rounded-xl bg-slate-900 dark:bg-white text-white dark:text-slate-900 transition-opacity hover:opacity-90 active:opacity-80 disabled:opacity-30 disabled:cursor-not-allowed mb-0.5"
          aria-label="메시지 전송"
          @click="$emit('submit')"
        >
          <!-- 로딩 스피너 -->
          <svg
            v-if="isLoading"
            class="animate-spin h-4 w-4"
            xmlns="http://www.w3.org/2000/svg"
            fill="none"
            viewBox="0 0 24 24"
          >
            <circle
              class="opacity-25"
              cx="12"
              cy="12"
              r="10"
              stroke="currentColor"
              stroke-width="4"
            />
            <path
              class="opacity-75"
              fill="currentColor"
              d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"
            />
          </svg>
          <Icon v-else name="send" class="text-lg" />
        </button>
      </div>

      <!-- 드래그 오버 오버레이 -->
      <div
        v-if="isDragOver"
        class="absolute inset-0 rounded-2xl flex items-center justify-center bg-primary/10 pointer-events-none"
      >
        <p class="text-sm text-primary font-medium">파일을 여기에 놓으세요</p>
      </div>
    </div>
  </div>
</template>
