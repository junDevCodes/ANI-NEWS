<script setup lang="ts">
/**
 * TheSideNav 컴포넌트
 * 데스크톱: 좌측 고정 네비게이션 바
 * 모바일: 하단 고정 네비게이션 바
 * 모든 메뉴는 인증 상태와 무관하게 항상 표시
 */
import { useAuthStore } from "@/entities/auth/model/store";
import type { NavItem } from "@/shared/model";
import { computed } from "vue";
import { useRouter } from "vue-router";

// ============================================
// Props 정의
// ============================================

interface Props {
  /** 현재 활성화된 메뉴 ID */
  activeId?: string;
}

const props = withDefaults(defineProps<Props>(), {
  activeId: "home",
});

const authStore = useAuthStore();

/** 네비게이션 아이템 (admin 메뉴는 관리자에게만 표시) */
const navItems = computed<NavItem[]>(() => {
  const items: NavItem[] = [
    {
      id: "home",
      icon: "home",
      label: "홈",
      to: "/",
      isAuth: false,
    },
    {
      id: "explore",
      icon: "explore",
      label: "탐색",
      to: "/explore",
      isAuth: false,
    },
    {
      id: "chat",
      icon: "chat",
      label: "채팅 기록",
      to: "/chat",
      isAuth: true,
    },
  ];

  // 관리자 메뉴 (admin 역할인 경우에만 표시)
  if (authStore.isAdmin) {
    items.push({
      id: "admin",
      icon: "admin_panel_settings",
      label: "관리자",
      to: "/admin",
      isAuth: true,
    });
  }

  return items;
});

// ============================================
// Computed
// ============================================

/**
 * 현재 활성 아이템인지 확인
 */
function isActive(itemId: string): boolean {
  return props.activeId === itemId;
}

// ============================================
// Methods
// ============================================

const router = useRouter();

/**
 * 네비게이션 아이템 클릭 핸들러
 */
function handleNavClick(item: NavItem): void {
  if (item.to) router.push(item.to);
}
</script>

<template>
  <!-- 데스크톱 사이드 네비게이션 -->
  <nav class="fixed left-0 top-1/2 -translate-y-1/2 z-10 hidden lg:flex flex-col gap-6 pl-3 pr-1" aria-label="메인 네비게이션">
    <div class="flex flex-col gap-2 p-1.5 rounded-xl bg-white/80 dark:bg-slate-900/80 backdrop-blur-md shadow-sm">
      <button v-for="item in navItems" :key="item.id" type="button" :class="[
        'p-2.5 rounded-lg transition-colors duration-150',
        'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50',
        isActive(item.id)
          ? 'bg-slate-100 dark:bg-slate-800 text-slate-900 dark:text-white'
          : 'hover:bg-slate-50 dark:hover:bg-slate-800/50 text-slate-500 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white',
      ]" :aria-label="item.label" :aria-current="isActive(item.id) ? 'page' : undefined" @click="handleNavClick(item)">
        <span class="material-symbols-outlined">{{ item.icon }}</span>
      </button>
    </div>
  </nav>

  <!-- 모바일 하단 네비게이션 -->
  <nav class="z-10 lg:hidden bg-white dark:bg-slate-950 border-t border-slate-200 dark:border-slate-800 px-2 pb-safe"
    aria-label="모바일 네비게이션">
    <div class="flex items-center justify-around h-14">
      <button v-for="item in navItems" :key="item.id" type="button" :class="[
        'flex flex-col items-center justify-center gap-0.5 px-4 py-1.5 transition-colors duration-150',
        isActive(item.id)
          ? 'text-slate-900 dark:text-white'
          : 'text-slate-400 dark:text-slate-500',
        authStore.isAuthenticated || !item.isAuth ? '' : 'hidden',
      ]" @click="handleNavClick(item)">
        <span class="material-symbols-outlined text-xl">{{ item.icon }}</span>
        <span class="text-[10px] mt-0.5">{{ item.label }}</span>
      </button>
    </div>
  </nav>
</template>
