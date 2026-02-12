<script setup lang="ts">
/**
 * ChatInput 컴포넌트
 * 채팅 메시지 입력창 (자동 높이 조절 + Shift+Enter 줄바꿈)
 */
import { onMounted, ref, watch } from "vue";
import Icon from "@/shared/ui/Icon.vue";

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
}

const props = withDefaults(defineProps<Props>(), {
  placeholder: "AI에게 질문하세요...",
  isLoading: false,
  disabled: false,
});

// ============================================
// Emits 정의
// ============================================

const emit = defineEmits<{
  "update:modelValue": [value: string];
  submit: [];
}>();

// ============================================
// Local State
// ============================================

/** 텍스트 입력 참조 */
const textareaRef = ref<HTMLTextAreaElement | null>(null);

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
    if (!props.disabled && props.modelValue.trim()) {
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
  <div class="px-4 pb-4 pt-2">
    <div
      class="glass-input rounded-2xl p-2 flex items-end gap-2 transition-colors duration-150 focus-within:ring-1 focus-within:ring-slate-400/50 dark:focus-within:ring-slate-500/50 max-w-3xl mx-auto"
    >
      <!-- 텍스트 입력 -->
      <textarea
        ref="textareaRef"
        :value="modelValue"
        :placeholder="placeholder"
        :disabled="disabled"
        rows="1"
        class="flex-1 bg-transparent border-none focus:ring-0 text-sm md:text-base py-2.5 px-3 text-slate-900 dark:text-white placeholder:text-slate-400 dark:placeholder:text-slate-600 resize-none min-h-[40px] disabled:opacity-50"
        @input="handleInput"
        @keydown="handleKeyDown"
      />

      <!-- 전송 버튼 -->
      <button
        type="button"
        :disabled="disabled || !modelValue.trim()"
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
  </div>
</template>
