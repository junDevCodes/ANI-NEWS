<script setup lang="ts">
/**
 * TheHeader 컴포넌트
 * 고정 상단 헤더 (로고, 알림, 설정, 프로필/로그인)
 * 비로그인 시 로그인 모달을 열고, 로그인 시 프로필+로그아웃 표시
 */
import { useAuthStore } from "@/entities/session/model/store";
import { computed } from "vue";
import { useRouter } from "vue-router";
import { IconButton } from ".";
import Avatar from "./Avatar.vue";

// ============================================
// Router / Store 연결
// ============================================

const router = useRouter();
const authStore = useAuthStore();

// ============================================
// Computed
// ============================================

/** 사용자 프로필 이미지 */
const profileImageUrl = computed(() => authStore.profileImageUrl);

/** 사용자 이름 */
const displayName = computed(() => authStore.displayName);

/** 인증 여부 */
const isAuthenticated = computed(() => authStore.isAuthenticated);

// ============================================
// Emits 정의
// ============================================

defineEmits<{
  notificationClick: [];
}>();

// ============================================
// 메서드
// ============================================

/** 로그인 모달 열기 */
function openLogin() {
  authStore.openLoginModal();
}

/** 로그아웃 */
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
      <!-- 로고 영역 -->
      <button
        type="button"
        class="flex items-center gap-2.5 group cursor-pointer"
        @click="router.push('/')"
      >
        <!-- 로고 아이콘 -->
        <div
          class="w-8 h-8 bg-slate-900 dark:bg-white rounded-lg flex items-center justify-center text-white dark:text-slate-900"
        >
          <span class="material-symbols-outlined text-[22px] font-bold">
            query_stats
          </span>
        </div>
        <!-- 브랜드명 -->
        <h1
          class="text-xl font-black tracking-tighter text-slate-900 dark:text-white"
        >
          ANI
        </h1>
      </button>

      <!-- 우측 액션 그룹 -->
      <div class="flex items-center gap-1">
        <!-- 알림 버튼 (로그인 시만) -->
        <!-- TODO: 알림의 역할 알아내기, 페이지 별로 동작이 다른지 알아내기 -->
        <IconButton
          v-if="isAuthenticated"
          icon="notifications"
          size="md"
          variant="ghost"
          aria-label="알림"
          @click="$emit('notificationClick')"
        />

        <!-- 설정 버튼 -->
        <IconButton
          icon="settings"
          size="md"
          variant="ghost"
          aria-label="설정"
          @click="router.push('/settings')"
        />

        <!-- 구분선 -->
        <div class="h-4 w-[1px] bg-slate-300 dark:bg-slate-700 mx-1" />

        <!-- 로그인 상태: 프로필 + 로그아웃 -->
        <template v-if="isAuthenticated">
          <!-- TODO: router.push 함수 to 파라미터 값 수정하기 -->
          <button
            type="button"
            class="flex items-center gap-2 pl-1 group"
            aria-label="프로필 메뉴"
            @click="router.push('/history')"
          >
            <Avatar
              :src="profileImageUrl ?? undefined"
              :alt="displayName"
              size="md"
            />
          </button>
          <IconButton
            icon="logout"
            aria-label="로그아웃"
            @click="handleLogout"
          />
        </template>

        <!-- 비로그인 상태: 로그인 버튼 (모달 열기) -->
        <button
          v-else
          type="button"
          class="px-4 py-1.5 rounded-lg bg-slate-900 dark:bg-white text-white dark:text-slate-900 text-sm font-semibold hover:bg-slate-800 dark:hover:bg-slate-100 transition-colors"
          @click="openLogin"
        >
          로그인
        </button>
      </div>
    </div>
  </header>
</template>
