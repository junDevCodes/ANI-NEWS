<script setup lang="ts">
/**
 * SearchBox 컴포넌트
 * AI 검색 입력창 (글래스모피즘 디자인)
 */
import { ref, watch, onMounted } from 'vue'
import IconButton from './IconButton.vue'

// ============================================
// Props 정의
// ============================================

interface Props {
  /** 현재 입력값 (v-model) */
  modelValue: string
  /** 플레이스홀더 텍스트 */
  placeholder?: string
  /** 로딩 상태 */
  isLoading?: boolean
  /** 비활성화 여부 */
  disabled?: boolean
}

const props = withDefaults(defineProps<Props>(), {
  placeholder: '뉴스, 경제, 정치 등 궁금한 것을 검색하세요...',
  isLoading: false,
  disabled: false
})

// ============================================
// Emits 정의
// ============================================

const emit = defineEmits<{
  'update:modelValue': [value: string]
  submit: []
  attachClick: []
  webSearchClick: []
  voiceClick: []
}>()

// ============================================
// Local State
// ============================================

/** 텍스트 입력 참조 */
const textareaRef = ref<HTMLTextAreaElement | null>(null)

// ============================================
// Methods
// ============================================

/**
 * 입력값 업데이트 핸들러
 */
function handleInput(event: Event): void {
  const target = event.target as HTMLTextAreaElement
  emit('update:modelValue', target.value)
  adjustHeight()
}

/**
 * 엔터키 처리 (Shift+Enter는 줄바꿈)
 */
function handleKeyDown(event: KeyboardEvent): void {
  if (event.key === 'Enter' && !event.shiftKey) {
    event.preventDefault()
    if (!props.disabled && props.modelValue.trim()) {
      emit('submit')
    }
  }
}

/**
 * 텍스트 영역 높이 자동 조절
 */
function adjustHeight(): void {
  if (textareaRef.value) {
    textareaRef.value.style.height = 'auto'
    const newHeight = Math.min(textareaRef.value.scrollHeight, 200)
    textareaRef.value.style.height = `${newHeight}px`
  }
}

/**
 * 검색 버튼 클릭
 */
function handleSubmit(): void {
  if (!props.disabled && props.modelValue.trim()) {
    emit('submit')
  }
}

// ============================================
// Lifecycle
// ============================================

// 값 변경 시 높이 조절
watch(() => props.modelValue, () => {
  adjustHeight()
})

onMounted(() => {
  adjustHeight()
})

// ============================================
// Expose
// ============================================

defineExpose({
  focus: () => textareaRef.value?.focus(),
  clear: () => {
    emit('update:modelValue', '')
    if (textareaRef.value) {
      textareaRef.value.style.height = 'auto'
    }
  }
})
</script>

<template>
  <div class="w-full group relative">
    <!-- 메인 입력 컨테이너 -->
    <div
      class="relative glass-input rounded-2xl p-2 flex flex-col transition-colors duration-150 focus-within:ring-1 focus-within:ring-slate-400/50 dark:focus-within:ring-slate-500/50"
    >
      <!-- 텍스트 입력 영역 -->
      <div class="flex items-center px-4 pt-4 pb-2">
        <textarea
          ref="textareaRef"
          :value="modelValue"
          :placeholder="placeholder"
          :disabled="disabled"
          rows="1"
          class="w-full bg-transparent border-none focus:ring-0 text-base md:text-lg py-2 px-2 text-slate-900 dark:text-white placeholder:text-slate-400 dark:placeholder:text-slate-600 resize-none min-h-[48px] disabled:opacity-50"
          @input="handleInput"
          @keydown="handleKeyDown"
        />
      </div>

      <!-- 하단 액션 버튼 영역 -->
      <div class="flex items-center justify-between px-3 pb-2 pt-1">
        <!-- 좌측 버튼 그룹 -->
        <div class="flex items-center gap-1">
          <!-- 첨부 버튼 -->
          <IconButton
            icon="add"
            label="첨부"
            size="md"
            variant="ghost"
            aria-label="파일 첨부"
            @click="$emit('attachClick')"
          />

          <!-- 웹 검색 버튼 -->
          <IconButton
            icon="public"
            label="웹 검색"
            size="md"
            variant="ghost"
            aria-label="웹 검색 활성화"
            @click="$emit('webSearchClick')"
          />
        </div>

        <!-- 우측 버튼 그룹 -->
        <div class="flex items-center gap-2">
          <!-- 음성 입력 버튼 -->
          <IconButton
            icon="mic"
            size="md"
            variant="ghost"
            aria-label="음성으로 검색"
            @click="$emit('voiceClick')"
          />

          <!-- 검색 버튼 -->
          <button
            type="button"
            :disabled="disabled || !modelValue.trim()"
            class="flex items-center gap-2 bg-slate-900 dark:bg-white text-white dark:text-slate-900 px-5 py-2.5 rounded-xl font-bold transition-opacity hover:opacity-90 active:opacity-80 shadow-sm disabled:opacity-50 disabled:cursor-not-allowed"
            @click="handleSubmit"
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
            <span v-else class="text-sm">검색</span>
            <span
              v-if="!isLoading"
              class="material-symbols-outlined text-[18px]"
            >
              arrow_upward
            </span>
          </button>
        </div>
      </div>
    </div>
  </div>
</template>
