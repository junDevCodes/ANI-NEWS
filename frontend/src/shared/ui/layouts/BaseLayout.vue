<script setup lang="ts">
/**
 * BaseLayout 컴포넌트
 * 모든 페이지의 공통 레이아웃 (헤더, 메인, 사이드네비게이션)
 */
import { TheHeader, TheSideNav } from "@/shared/ui";

interface Props {
  /** 현재 활성화된 네비게이션 ID */
  activeNavId?: string;
  /** 메인 영역 클래스 (기본값: "flex-1 overflow-y-auto") */
  mainClass?: string;
}

withDefaults(defineProps<Props>(), {
  activeNavId: undefined,
  mainClass: "flex-1 overflow-y-auto",
});
</script>

<template>
  <div
    class="mesh-bg font-sans h-screen overflow-y-hidden text-slate-900 dark:text-slate-100 flex flex-col transition-colors duration-150"
  >
    <!-- 헤더 -->
    <TheHeader />

    <!-- 메인 컨텐츠 영역 -->
    <main :class="mainClass">
      <slot />
    </main>

    <!-- 푸터 (모달 등) -->
    <slot name="footer" />

    <!-- 사이드 네비게이션 -->
    <TheSideNav :active-id="activeNavId" />
  </div>
</template>
