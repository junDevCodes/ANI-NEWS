<script setup lang="ts">
/**
 * 관리자 대시보드 스켈레톤 페이지
 * 실제 기능은 프론트엔드 팀이 구현 예정
 */
import Icon from "@/shared/ui/Icon.vue";
</script>

<template>
  <div class="min-h-screen p-6">
    <header class="mb-8">
      <h1 class="text-2xl font-bold text-slate-900 dark:text-white">
        <Icon name="admin_panel_settings" class="align-middle mr-2" />
        관리자 대시보드
      </h1>
      <p class="mt-2 text-slate-500 dark:text-slate-400">
        시스템 관리 및 통계를 확인할 수 있습니다.
      </p>
    </header>

    <!-- 스켈레톤 카드 영역 -->
    <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
      <div class="p-6 rounded-xl bg-white/80 dark:bg-slate-900/80 backdrop-blur-md shadow-sm">
        <h2 class="text-lg font-semibold text-slate-700 dark:text-slate-200 mb-2">사용자 관리</h2>
        <p class="text-sm text-slate-500 dark:text-slate-400">구현 예정</p>
      </div>
      <div class="p-6 rounded-xl bg-white/80 dark:bg-slate-900/80 backdrop-blur-md shadow-sm">
        <h2 class="text-lg font-semibold text-slate-700 dark:text-slate-200 mb-2">기사 관리</h2>
        <p class="text-sm text-slate-500 dark:text-slate-400">구현 예정</p>
      </div>
      <div class="p-6 rounded-xl bg-white/80 dark:bg-slate-900/80 backdrop-blur-md shadow-sm">
        <h2 class="text-lg font-semibold text-slate-700 dark:text-slate-200 mb-2">시스템 통계</h2>
        <p class="text-sm text-slate-500 dark:text-slate-400">구현 예정</p>
      </div>
    </div>
  </div>
</template>
