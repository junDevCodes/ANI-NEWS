<script setup lang="ts">
import { useAuthStore } from "@/entities/auth/model/store";
import type { NavItem } from "@/shared/model";
import { computed } from "vue";
import { useRouter } from "vue-router";

interface Props {
  activeId?: string;
}

const props = withDefaults(defineProps<Props>(), {
  activeId: "home",
});

const authStore = useAuthStore();
const router = useRouter();

/** ³×ºñ°ÔÀÌ¼Ç ¾ÆÀÌÅÛ (admin ¸Ş´º´Â °ü¸®ÀÚ¿¡°Ô¸¸ Ç¥½Ã) */
const navItems = computed<NavItem[]>(() => {
  const items: NavItem[] = [
    {
      id: "home",
      icon: "home",
      label: "È¨",
      to: "/",
      isAuth: false,
    },
    {
      id: "explore",
      icon: "explore",
      label: "Å½»ö",
      to: "/explore",
      isAuth: false,
    },
    {
      id: "chat",
      icon: "chat",
      label: "Ã¤ÆÃ",
      to: "/chat",
      isAuth: true,
    },
    {
      id: "analytics",
      icon: "query_stats",
      label: "Åë°è",
      to: "/analytics",
      isAuth: true,
    },
  ];

  // °ü¸®ÀÚ ¸Ş´º (admin ¿ªÇÒÀÏ °æ¿ì¿¡¸¸ Ç¥½Ã)
  if (authStore.isAdmin) {
    items.push({
      id: "admin",
      icon: "admin_panel_settings",
      label: "°ü¸®ÀÚ",
      to: "/admin",
      isAuth: true,
    });
  }

/** ë„¤ë¹„ê²Œì´ì…˜ ì•„ì´í…œ (admin ë©”ë‰´ëŠ” ê´€ë¦¬ìì—ê²Œë§Œ í‘œì‹œ) */
const navItems = computed<NavItem[]>(() => {
  const items: NavItem[] = [
    {
      id: "home",
      icon: "home",
      label: "í™ˆ",
      to: "/",
      isAuth: false,
    },
    {
      id: "explore",
      icon: "explore",
      label: "íƒìƒ‰",
      to: "/explore",
      isAuth: false,
    },
    {
      id: "chat",
      icon: "chat",
      label: "ì±„íŒ… ê¸°ë¡",
      to: "/chat",
      isAuth: true,
    },
  ];

  // ê´€ë¦¬ì ë©”ë‰´ (admin ì—­í• ì¸ ê²½ìš°ì—ë§Œ í‘œì‹œ)
  if (authStore.isAdmin) {
    items.push({
      id: "admin",
      icon: "admin_panel_settings",
      label: "ê´€ë¦¬ì",
      to: "/admin",
      isAuth: true,
    });
  }

  return items;
});

const visibleNavItems = computed(() =>
  navItems.value.filter((item) => authStore.isAuthenticated || !item.isAuth),
);

function isActive(itemId: string): boolean {
  return props.activeId === itemId;
}

function handleNavClick(item: NavItem): void {
  if (item.to) {
    void router.push(item.to);
  }
}
</script>

<template>
  <nav
    class="fixed left-0 top-1/2 -translate-y-1/2 z-10 hidden lg:flex flex-col gap-6 pl-3 pr-1"
    aria-label="¸ŞÀÎ ³×ºñ°ÔÀÌ¼Ç"
  >
    <div class="flex flex-col gap-2 p-1.5 rounded-xl bg-white/80 dark:bg-slate-900/80 backdrop-blur-md shadow-sm">
      <button
        v-for="item in visibleNavItems"
        :key="item.id"
        type="button"
        :class="[
          'p-2.5 rounded-lg transition-colors duration-150',
          'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50',
          isActive(item.id)
            ? 'bg-slate-100 dark:bg-slate-800 text-slate-900 dark:text-white'
            : 'hover:bg-slate-50 dark:hover:bg-slate-800/50 text-slate-500 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white',
        ]"
        :aria-label="item.label"
        :aria-current="isActive(item.id) ? 'page' : undefined"
        @click="handleNavClick(item)"
      >
        <span class="material-symbols-outlined">{{ item.icon }}</span>
      </button>
    </div>
  </nav>

  <nav
    class="z-10 lg:hidden bg-white dark:bg-slate-950 border-t border-slate-200 dark:border-slate-800 px-2 pb-safe"
    aria-label="¸ğ¹ÙÀÏ ³×ºñ°ÔÀÌ¼Ç"
  >
    <div class="flex items-center justify-around h-14">
      <button
        v-for="item in visibleNavItems"
        :key="item.id"
        type="button"
        :class="[
          'flex flex-col items-center justify-center gap-0.5 px-4 py-1.5 transition-colors duration-150',
          isActive(item.id)
            ? 'text-slate-900 dark:text-white'
            : 'text-slate-400 dark:text-slate-500',
        ]"
        @click="handleNavClick(item)"
      >
        <span class="material-symbols-outlined text-xl">{{ item.icon }}</span>
        <span class="text-[10px] mt-0.5">{{ item.label }}</span>
      </button>
    </div>
  </nav>
</template>
