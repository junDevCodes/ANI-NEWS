<script setup lang="ts">
/**
 * App 루트 컴포넌트
 * 애플리케이션 최상위 레이아웃
 * LoginModal을 전역으로 렌더링
 */
import { onMounted } from 'vue'
import { RouterView } from 'vue-router'
import { useThemeStore } from '@/stores/themeStore'
import { LoginModal } from '@/components/ui'

// ============================================
// Store 초기화
// ============================================

const themeStore = useThemeStore()

// ============================================
// Lifecycle
// ============================================

onMounted(() => {
  // 테마 초기화
  themeStore.applyTheme()
  themeStore.initSystemThemeListener()
})
</script>

<template>
  <RouterView />
  <!-- 로그인/회원가입 모달 (전역) -->
  <LoginModal />
</template>

<style>
/* 전역 스타일은 main.css에서 관리 */
</style>
