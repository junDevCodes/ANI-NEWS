import { createRouter, createWebHistory } from 'vue-router'
import type { RouteRecordRaw } from 'vue-router'

const routes: RouteRecordRaw[] = [
  {
    path: '/',
    name: 'Home',
    component: () => import('@/views/MainPage.vue'),
    meta: {
      title: 'ANI - AI 뉴스 인텔리전스'
    }
  },
  {
    path: '/explore',
    name: 'Explore',
    component: () => import('@/views/ExplorePage.vue'),
    meta: {
      title: '탐색 - ANI'
    }
  },
  {
    path: '/chat',
    name: 'Chat',
    component: () => import('@/views/ChatPage.vue'),
    meta: {
      title: 'AI 채팅 - ANI'
    }
  },
  {
    path: '/history',
    name: 'History',
    component: () => import('@/views/PlaceholderPage.vue'),
    props: {
      title: '히스토리',
      description: '대화 이력을 확인하는 화면입니다.'
    },
    meta: {
      title: '히스토리 - ANI'
    }
  },
  {
    path: '/settings',
    name: 'Settings',
    component: () => import('@/views/PlaceholderPage.vue'),
    props: {
      title: '설정',
      description: '개인화 설정을 관리하는 화면입니다.'
    },
    meta: {
      title: '설정 - ANI'
    }
  },
  {
    path: '/:pathMatch(.*)*',
    name: 'NotFound',
    redirect: '/'
  }
]

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes,
  scrollBehavior(_to, _from, savedPosition) {
    if (savedPosition) {
      return savedPosition
    }
    return { top: 0 }
  }
})

router.beforeEach((to) => {
  const title = to.meta.title as string | undefined
  if (title) {
    document.title = title
  }
  return true
})

export default router
