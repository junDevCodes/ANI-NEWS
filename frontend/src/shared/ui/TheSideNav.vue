<script setup lang="ts">
import { useAuthStore } from "@/entities/auth/model/authStore";
import type { NavItem } from "@/shared/model";
import { computed, onBeforeUnmount, onMounted, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import Icon from "./Icon.vue";
import { useProfileStore } from "@/features/profile";

interface Props {
  activeId?: string;
}

const props = defineProps<Props>();

const authStore = useAuthStore();
const profileStore = useProfileStore();
const route = useRoute();
const router = useRouter();
const isDesktop = ref<boolean>(
  typeof window === "undefined" ? true : window.innerWidth >= 1024,
);

function updateViewportMode(): void {
  if (typeof window === "undefined") {
    return;
  }
  isDesktop.value = window.innerWidth >= 1024;
}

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
      label: "채팅",
      to: "/chat",
      isAuth: true,
    },
    {
      id: "analytics",
      icon: "query_stats",
      label: "통계",
      to: "/analytics",
      isAuth: true,
    },
  ];

  // 관리자 메뉴 (admin 역할일 경우에만 표시)
  if (profileStore.isAdmin) {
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

const visibleNavItems = computed(() =>
  navItems.value.filter((item) => authStore.isAuthenticated || !item.isAuth),
);

/** 현재 라우트를 기반으로 활성 네비게이션 아이템을 자동 감지한다. */
function isActive(itemId: string): boolean {
  // 부모에서 명시적으로 전달한 경우 우선 사용
  if (props.activeId) {
    return props.activeId === itemId;
  }
  // 자동 감지: 라우트 경로 기반
  const item = navItems.value.find((n) => n.id === itemId);
  if (!item?.to) return false;
  // 홈은 정확히 "/" 일 때만 활성
  if (item.to === "/") return route.path === "/";
  return route.path.startsWith(item.to);
}

function handleNavClick(item: NavItem): void {
  if (item.to) {
    void router.push(item.to);
  }
}

onMounted(() => {
  if (typeof window === "undefined") {
    return;
  }
  updateViewportMode();
  window.addEventListener("resize", updateViewportMode);
});

onBeforeUnmount(() => {
  if (typeof window === "undefined") {
    return;
  }
  window.removeEventListener("resize", updateViewportMode);
});
</script>

<template>
  <nav
    v-if="isDesktop"
    class="fixed left-0 top-1/2 -translate-y-1/2 z-10 flex flex-col gap-6 pl-3 pr-1"
    aria-label="메인 네비게이션"
  >
    <div class="flex flex-col gap-2 p-1.5 rounded-xl bg-transparent dark:bg-slate-900/80 backdrop-blur-sm shadow-sm">
      <button v-for="item in visibleNavItems" :key="item.id" type="button" :class="[
        'p-2.5 rounded-lg transition-colors duration-150',
        'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50',
        isActive(item.id)
          ? 'bg-slate-100 dark:bg-slate-800 text-slate-900 dark:text-white'
          : 'hover:bg-slate-50 dark:hover:bg-slate-800/50 text-slate-500 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white',
      ]" :aria-label="item.label" :aria-current="isActive(item.id) ? 'page' : undefined" @click="handleNavClick(item)">
        <Icon :name="item.icon" />
      </button>
    </div>
  </nav>

  <nav
    v-else
    class="z-10 bg-white dark:bg-slate-950 border-t border-slate-200 dark:border-slate-800 px-2 pb-safe"
    aria-label="모바일 네비게이션"
  >
    <div class="flex items-center justify-around h-14">
      <button v-for="item in visibleNavItems" :key="item.id" type="button" :class="[
        'flex flex-col items-center justify-center gap-0.5 px-4 py-1.5 transition-colors duration-150',
        isActive(item.id)
          ? 'text-slate-900 dark:text-white'
          : 'text-slate-400 dark:text-slate-500',
      ]" @click="handleNavClick(item)">
        <Icon :name="item.icon" />
        <span class="text-[10px] mt-0.5">{{ item.label }}</span>
      </button>
    </div>
  </nav>
</template>
