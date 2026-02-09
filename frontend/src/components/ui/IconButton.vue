<script setup lang="ts">
/**
 * IconButton 컴포넌트
 * Material Symbols 아이콘을 사용하는 버튼 컴포넌트
 */

// ============================================
// Props 정의
// ============================================

interface Props {
  /** Material Symbols 아이콘 이름 */
  icon: string
  /** 버튼 라벨 (선택적) */
  label?: string
  /** 버튼 크기 */
  size?: 'sm' | 'md' | 'lg'
  /** 버튼 스타일 변형 */
  variant?: 'ghost' | 'solid' | 'outline'
  /** 비활성화 여부 */
  disabled?: boolean
  /** 접근성 라벨 */
  ariaLabel?: string
}

const props = withDefaults(defineProps<Props>(), {
  size: 'md',
  variant: 'ghost',
  disabled: false
})

// ============================================
// Emits 정의
// ============================================

const emit = defineEmits<{
  click: [event: MouseEvent]
}>()

// ============================================
// Computed 스타일
// ============================================

/** 크기별 클래스 */
const sizeClasses: Record<string, string> = {
  sm: 'p-1.5 text-[16px]',
  md: 'p-2.5 text-[20px]',
  lg: 'p-3 text-[24px]'
}

/** 스타일 변형별 클래스 */
const variantClasses: Record<string, string> = {
  ghost: 'text-slate-500 dark:text-slate-400 hover:text-primary hover:bg-primary/5',
  solid: 'bg-slate-900 dark:bg-white text-white dark:text-slate-900 hover:scale-105 active:scale-95 shadow-lg',
  outline: 'border border-slate-300 dark:border-slate-700 text-slate-600 dark:text-slate-400 hover:border-primary hover:text-primary'
}

// ============================================
// 이벤트 핸들러
// ============================================

function handleClick(event: MouseEvent): void {
  if (!props.disabled) {
    emit('click', event)
  }
}
</script>

<template>
  <button
    type="button"
    :class="[
      'inline-flex items-center justify-center gap-2 rounded-xl transition-all duration-200',
      'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50',
      'disabled:opacity-50 disabled:cursor-not-allowed',
      sizeClasses[size],
      variantClasses[variant]
    ]"
    :disabled="disabled"
    :aria-label="ariaLabel ?? label ?? icon"
    @click="handleClick"
  >
    <span
      class="material-symbols-outlined"
      :class="[
        size === 'sm' && 'text-[16px]',
        size === 'md' && 'text-[20px]',
        size === 'lg' && 'text-[24px]'
      ]"
    >
      {{ icon }}
    </span>
    <span
      v-if="label"
      class="text-sm font-medium"
      :class="size === 'sm' ? 'hidden' : 'hidden sm:inline'"
    >
      {{ label }}
    </span>
  </button>
</template>
