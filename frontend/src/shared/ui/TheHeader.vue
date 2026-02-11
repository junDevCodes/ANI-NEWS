<script setup lang="ts">
/**
 * TheHeader 而댄룷?뚰듃
 * 怨좎젙 ?곷떒 ?ㅻ뜑 (濡쒓퀬, ?뚮┝, ?ㅼ젙, ?꾨줈??濡쒓렇??
 * 鍮꾨줈洹몄씤 ??濡쒓렇??紐⑤떖???닿퀬, 濡쒓렇?????꾨줈??濡쒓렇?꾩썐 ?쒖떆
 */
import { useAuthStore } from "@/entities/auth/model/store";
import { computed } from "vue";
import { useRouter } from "vue-router";
import { IconButton } from ".";
import Avatar from "./Avatar.vue";

// ============================================
// Router / Store ?곌껐
// ============================================

const router = useRouter();
const authStore = useAuthStore();

// ============================================
// Computed
// ============================================

/** ?ъ슜???꾨줈???대?吏 */
const profileImageUrl = computed(() => authStore.profileImageUrl);

/** ?ъ슜???대쫫 */
const displayName = computed(() => authStore.displayName);

/** ?몄쬆 ?щ? */
const isAuthenticated = computed(() => authStore.isAuthenticated);

// ============================================
// Emits ?뺤쓽
// ============================================

defineEmits<{
  notificationClick: [];
}>();

// ============================================
// 硫붿꽌??
// ============================================

/** 濡쒓렇??紐⑤떖 ?닿린 */
function openLogin() {
  authStore.openLoginModal();
}

/** 濡쒓렇?꾩썐 */
async function handleLogout() {
  await authStore.logout();
  router.push("/");
}
</script>

<template>
  <header
    class="w-full px-4 sm:px-6 lg:px-8 bg-white/90 dark:bg-slate-950/90 backdrop-blur-md"
  >
    <div class="flex items-center justify-between h-14">
      <!-- 濡쒓퀬 ?곸뿭 -->
      <button
        type="button"
        class="flex items-center gap-2.5 group cursor-pointer"
        @click="router.push('/')"
      >
        <!-- 濡쒓퀬 ?꾩씠肄?-->
        <div
          class="w-8 h-8 bg-slate-900 dark:bg-white rounded-lg flex items-center justify-center text-white dark:text-slate-900"
        >
          <span class="material-symbols-outlined text-[22px] font-bold">
            query_stats
          </span>
        </div>
        <!-- 釉뚮옖?쒕챸 -->
        <h1
          class="text-xl font-black tracking-tighter text-slate-900 dark:text-white"
        >
          ANI
        </h1>
      </button>

      <!-- ?곗륫 ?≪뀡 洹몃９ -->
      <div class="flex items-center gap-1">
        <!-- ?뚮┝ 踰꾪듉 (濡쒓렇???쒕쭔) -->
        <!-- TODO: ?뚮┝????븷 ?뚯븘?닿린, ?섏씠吏 蹂꾨줈 ?숈옉???ㅻⅨ吏 ?뚯븘?닿린 -->
        <IconButton
          v-if="isAuthenticated"
          icon="notifications"
          size="md"
          variant="ghost"
          aria-label="?뚮┝"
          @click="$emit('notificationClick')"
        />

        <!-- ?ㅼ젙 踰꾪듉 -->
        <IconButton
          icon="settings"
          size="md"
          variant="ghost"
          aria-label="?ㅼ젙"
          @click="router.push('/settings')"
        />

        <!-- 援щ텇??-->
        <div class="h-4 w-[1px] bg-slate-300 dark:bg-slate-700 mx-1" />

        <!-- 濡쒓렇???곹깭: ?꾨줈??+ 濡쒓렇?꾩썐 -->
        <template v-if="isAuthenticated">

          <button
            type="button"
            class="flex items-center gap-2 pl-1 group"
            aria-label="?꾨줈??硫붾돱"
            @click="router.push('/analytics')"
          >
            <Avatar
              :src="profileImageUrl ?? undefined"
              :alt="displayName"
              size="md"
            />
          </button>
          <IconButton
            icon="logout"
            aria-label="濡쒓렇?꾩썐"
            @click="handleLogout"
          />
        </template>

        <!-- 鍮꾨줈洹몄씤 ?곹깭: 濡쒓렇??踰꾪듉 (紐⑤떖 ?닿린) -->
        <button
          v-else
          type="button"
          class="px-4 py-1.5 rounded-lg bg-slate-900 dark:bg-white text-white dark:text-slate-900 text-sm font-semibold hover:bg-slate-800 dark:hover:bg-slate-100 transition-colors"
          @click="openLogin"
        >
          濡쒓렇??
        </button>
      </div>
    </div>
  </header>
</template>
