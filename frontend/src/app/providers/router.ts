import { useAuthStore } from "@/entities/auth/model/authStore";
import { useProfileStore } from "@/features/profile";
import { createRouter, createWebHistory } from "vue-router";
import type { RouteRecordRaw } from "vue-router";

const routes: RouteRecordRaw[] = [
  {
    path: "/",
    name: "Home",
    component: () => import("@/pages/main"),
    meta: {
      title: "ANI - AI 뉴스 큐레이션",
    },
  },
  {
    path: "/explore",
    name: "Explore",
    component: () => import("@/pages/explore"),
    meta: {
      title: "탐색 - ANI",
    },
  },
  {
    path: "/chat/:id?",
    name: "Chat",
    component: () => import("@/pages/chat"),
    props: true,
    meta: {
      title: "AI 채팅 - ANI",
      requiresAuth: true,
    },
  },
  {
    path: "/news/:id",
    name: "News",
    component: () => import("@/pages/news-detail"),
    meta: {
      title: "뉴스 - ANI",
    },
  },
  {
    path: "/analytics",
    name: "Analytics",
    component: () => import("@/pages/analytics"),
    props: {
      title: "통계",
      description: "사용자 통계를 확인하는 화면입니다.",
    },
    meta: {
      title: "통계 - ANI",
      requiresAuth: true,
    },
  },
  {
    path: "/url/analytics",
    redirect: "/analytics",
  },
  {
    path: "/profile",
    name: "Profile",
    component: () => import("@/pages/profile"),
    props: {
      title: "프로필",
      description: "사용자 프로필을 확인하는 화면입니다.",
    },
    meta: {
      title: "프로필 - ANI",
      requiresAuth: true,
    },
  },
  {
    path: "/settings",
    name: "Settings",
    component: () => import("@/pages/settings"),
    props: {
      title: "설정",
      description: "개인 설정을 관리하는 화면입니다.",
    },
    meta: {
      title: "설정 - ANI",
      requiresAuth: true,
    },
  },
  {
    path: "/admin",
    name: "Admin",
    component: () => import("@/pages/admin"),
    meta: {
      title: "관리자 - ANI",
      requiresAuth: true,
      requiresAdmin: true,
    },
  },
  {
    path: "/:pathMatch(.*)*",
    name: "NotFound",
    redirect: "/",
  },
];

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes,
  scrollBehavior(_to, _from, savedPosition) {
    if (savedPosition) {
      return savedPosition;
    }
    return { top: 0 };
  },
});

router.beforeEach(async (to) => {
  const title = to.meta.title as string | undefined;
  if (title) {
    document.title = title;
  }

  // 인증 필요 라우트 가드
  if (to.meta.requiresAuth) {
    const authStore = useAuthStore();
    const profileStore = useProfileStore();

    if (!authStore.isAuthenticated) {
      // 로그인 모달을 띄우고 홈으로 리다이렉트
      authStore.openLoginModal();
      return { path: "/" };
    }

    // 관리자 필요 라우트 가드: 프로필 미로드 시 먼저 로드
    if (to.meta.requiresAdmin) {
      if (!profileStore.profile) {
        await profileStore.loadProfile();
      }
      if (!profileStore.isAdmin) {
        return { path: "/" };
      }
    }
  }

  return true;
});

export default router;
