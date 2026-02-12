<script setup lang="ts">
/**
 * Tooltip 컴포넌트
 * 마우스 호버 시 툴팁을 표시하는 재사용 가능한 컴포넌트
 */
import { ref } from 'vue';

// ============================================
// Props
// ============================================

interface Props {
    /** 툴팁 내용 */
    content: string;
    /** 툴팁 위치 */
    position?: 'top' | 'bottom' | 'left' | 'right';
    /** 화살표 정렬 */
    arrowAlign?: 'start' | 'center' | 'end';
    /** 툴팁 표시 지연 시간 (ms) */
    delay?: number;
}

const props = withDefaults(defineProps<Props>(), {
    position: 'bottom',
    arrowAlign: 'center',
    delay: 200,
});

// ============================================
// State
// ============================================

const isVisible = ref(false);
let timeoutId: ReturnType<typeof setTimeout> | null = null;

// ============================================
// Methods
// ============================================

function showTooltip() {
    timeoutId = setTimeout(() => {
        isVisible.value = true;
    }, props.delay);
}

function hideTooltip() {
    if (timeoutId) {
        clearTimeout(timeoutId);
        timeoutId = null;
    }
    isVisible.value = false;
}

// ============================================
// Computed Classes
// ============================================

function getTooltipClasses(): string {
    const baseClasses = 'absolute z-50 px-3 py-1.5 text-xs font-medium text-white bg-slate-900 dark:bg-slate-700 rounded-lg shadow-lg whitespace-nowrap pointer-events-none transition-opacity duration-200';

    // 툴팁 위치 - arrow-align과 무관하게 항상 중앙 정렬
    const positionClasses: Record<string, string> = {
        top: 'bottom-full left-1/2 -translate-x-1/2 mb-2',
        bottom: 'top-full left-1/2 -translate-x-1/2 mt-2',
        left: 'right-full top-1/2 -translate-y-1/2 mr-2',
        right: 'left-full top-1/2 -translate-y-1/2 ml-2',
    };

    const opacityClass = isVisible.value ? 'opacity-100' : 'opacity-0';

    return `${baseClasses} ${positionClasses[props.position]} ${opacityClass}`;
}

function getArrowClasses(): string {
    const baseClasses = 'absolute w-2 h-2 bg-slate-900 dark:bg-slate-700 rotate-45';

    // 화살표 기본 위치
    const arrowPositionClasses: Record<string, string> = {
        top: 'bottom-[-4px]',
        bottom: 'top-[-4px]',
        left: 'right-[-4px]',
        right: 'left-[-4px]',
    };

    // 화살표 정렬 (arrow-align prop에 따라 화살표만 이동)
    const arrowAlignClasses: Record<string, Record<string, string>> = {
        top: {
            start: 'left-[16px]',
            center: 'left-1/2 -translate-x-1/2',
            end: 'right-[16px]',
        },
        bottom: {
            start: 'left-[16px]',
            center: 'left-1/2 -translate-x-1/2',
            end: 'right-[16px]',
        },
        left: {
            start: 'top-[16px]',
            center: 'top-1/2 -translate-y-1/2',
            end: 'bottom-[16px]',
        },
        right: {
            start: 'top-[16px]',
            center: 'top-1/2 -translate-y-1/2',
            end: 'bottom-[16px]',
        },
    };

    return `${baseClasses} ${arrowPositionClasses[props.position]} ${arrowAlignClasses[props.position][props.arrowAlign]}`;
}
</script>

<template>
    <div class="relative inline-block" @mouseenter="showTooltip" @mouseleave="hideTooltip">
        <!-- 슬롯: 툴팁이 적용될 요소 -->
        <slot />

        <!-- 툴팁 -->
        <div v-if="content" :class="getTooltipClasses()">
            {{ content }}
            <!-- 화살표 -->
            <div :class="getArrowClasses()" />
        </div>
    </div>
</template>
