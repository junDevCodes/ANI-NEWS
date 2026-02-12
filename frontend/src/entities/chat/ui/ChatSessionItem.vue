<script setup lang="ts">
/**
 * ChatSessionItem 컴포넌트
 * 세션 목록의 개별 세션 항목 (제목 + 상대시간 + 삭제)
 */
import type { ChatSession } from '@/entities/chat'
import Icon from '@/shared/ui/Icon.vue'

// ============================================
// Props 정의
// ============================================

interface Props {
  /** 채팅 세션 */
  session: ChatSession
  /** 활성 상태 여부 */
  isActive?: boolean
}

withDefaults(defineProps<Props>(), {
  isActive: false
})

// ============================================
// Emits 정의
// ============================================

const emit = defineEmits<{
  select: [session: ChatSession]
  delete: [session: ChatSession]
}>()

// ============================================
// Methods
// ============================================

/** 상대 시간 포맷 */
function formatRelativeTime(dateStr: string): string {
  try {
    const date = new Date(dateStr)
    const now = new Date()
    const diffMs = now.getTime() - date.getTime()
    const diffMin = Math.floor(diffMs / 60000)

    if (diffMin < 1) return '방금 전'
    if (diffMin < 60) return `${diffMin}분 전`

    const diffHour = Math.floor(diffMin / 60)
    if (diffHour < 24) return `${diffHour}시간 전`

    const diffDay = Math.floor(diffHour / 24)
    if (diffDay < 7) return `${diffDay}일 전`

    return date.toLocaleDateString('ko-KR', { month: 'short', day: 'numeric' })
  } catch {
    return ''
  }
}
</script>

<template>
  <div
    :class="[
      'w-full rounded-lg transition-colors duration-150 group relative',
      isActive
        ? 'bg-primary/10 border border-primary/30'
        : 'hover:bg-slate-50 dark:hover:bg-slate-800/50 border border-transparent'
    ]"
  >
    <button
      type="button"
      class="w-full text-left px-3 py-2.5 rounded-lg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50"
      :aria-current="isActive ? 'true' : undefined"
      @click="emit('select', session)"
    >
      <!-- 제목 -->
      <p class="text-sm text-slate-700 dark:text-slate-300 truncate pr-6">
        {{ session.title }}
      </p>

      <!-- 상대 시간 -->
      <p class="text-[10px] text-slate-400 dark:text-slate-500 mt-0.5">
        {{ formatRelativeTime(session.updatedAt || session.createdAt) }}
      </p>
    </button>

    <!-- 삭제 버튼 (hover 시 표시) -->
    <button
      type="button"
      class="absolute right-2 top-1/2 -translate-y-1/2 opacity-0 group-hover:opacity-100 p-1 rounded hover:bg-slate-200 dark:hover:bg-slate-700 transition-all"
      aria-label="세션 삭제"
      @click.stop="emit('delete', session)"
    >
      <Icon name="delete" class="text-base text-slate-400 hover:text-red-500" />
    </button>
  </div>
</template>
