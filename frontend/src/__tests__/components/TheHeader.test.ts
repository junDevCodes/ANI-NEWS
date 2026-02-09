/**
 * TheHeader 컴포넌트 테스트
 */
import { describe, it, expect, beforeEach, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import { setActivePinia, createPinia } from 'pinia'
import { useAuthStore } from '@/stores/authStore'
import TheHeader from '@/components/layout/TheHeader.vue'

// vue-router 모킹 (컴포넌트 내부의 useRouter 호출을 대체)
const mockPush = vi.fn()
vi.mock('vue-router', () => ({
  useRouter: () => ({
    push: mockPush
  })
}))

// 컴포넌트 스텁
const globalStubs = {
  IconButton: {
    template: '<button @click="$emit(\'click\')"><slot /></button>',
    props: ['icon', 'size', 'variant', 'ariaLabel']
  },
  Avatar: {
    template: '<div class="avatar"><slot /></div>',
    props: ['src', 'alt', 'size']
  }
}

describe('TheHeader', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    mockPush.mockClear()
  })

  describe('렌더링', () => {
    it('헤더가 렌더링되어야 한다', () => {
      const wrapper = mount(TheHeader, {
        global: { stubs: globalStubs }
      })

      expect(wrapper.find('header').exists()).toBe(true)
    })

    it('로고가 표시되어야 한다', () => {
      const wrapper = mount(TheHeader, {
        global: { stubs: globalStubs }
      })

      expect(wrapper.text()).toContain('ANI')
    })

    it('로고 아이콘이 표시되어야 한다', () => {
      const wrapper = mount(TheHeader, {
        global: { stubs: globalStubs }
      })

      const logoIcon = wrapper.find('.material-symbols-outlined')
      expect(logoIcon.exists()).toBe(true)
      expect(logoIcon.text()).toBe('query_stats')
    })

    it('프로필 영역이 표시되어야 한다', () => {
      // 인증 상태에서만 프로필 영역이 표시됨
      const authStore = useAuthStore()
      authStore.$patch({
        accessToken: 'test-token',
        user: { id: 1, email: 'test@test.com', username: 'testuser', createdAt: '2026-01-01' }
      })

      const wrapper = mount(TheHeader, {
        global: { stubs: globalStubs }
      })

      expect(wrapper.find('.avatar').exists()).toBe(true)
    })
  })

  describe('스타일', () => {
    it('fixed 포지션이 적용되어야 한다', () => {
      const wrapper = mount(TheHeader, {
        global: { stubs: globalStubs }
      })

      expect(wrapper.find('header').classes()).toContain('fixed')
    })

    it('상단에 위치해야 한다', () => {
      const wrapper = mount(TheHeader, {
        global: { stubs: globalStubs }
      })

      expect(wrapper.find('header').classes()).toContain('top-0')
    })

    it('z-index가 설정되어야 한다', () => {
      const wrapper = mount(TheHeader, {
        global: { stubs: globalStubs }
      })

      expect(wrapper.find('header').classes()).toContain('z-50')
    })
  })

  describe('이벤트', () => {
    it('로고 클릭 시 logoClick 이벤트를 emit해야 한다', async () => {
      const wrapper = mount(TheHeader, {
        global: { stubs: globalStubs }
      })

      const logoButton = wrapper.find('button')
      await logoButton.trigger('click')

      expect(wrapper.emitted('logoClick')).toBeTruthy()
    })

    it('프로필 클릭 시 profileClick 이벤트를 emit해야 한다', async () => {
      // 인증 상태에서 프로필 버튼이 표시됨
      const authStore = useAuthStore()
      authStore.$patch({
        accessToken: 'test-token',
        user: { id: 1, email: 'test@test.com', username: 'testuser', createdAt: '2026-01-01' }
      })

      const wrapper = mount(TheHeader, {
        global: { stubs: globalStubs }
      })

      // aria-label로 프로필 버튼을 정확히 찾음
      const profileButton = wrapper.find('button[aria-label="프로필 메뉴"]')
      await profileButton.trigger('click')

      expect(wrapper.emitted('profileClick')).toBeTruthy()
    })
  })

  describe('접근성', () => {
    it('로고 버튼이 클릭 가능해야 한다', () => {
      const wrapper = mount(TheHeader, {
        global: { stubs: globalStubs }
      })

      const logoButton = wrapper.find('button')
      expect(logoButton.attributes('type')).toBe('button')
    })

    it('프로필 버튼에 aria-label이 있어야 한다', () => {
      // 인증 상태에서 프로필 버튼이 표시됨
      const authStore = useAuthStore()
      authStore.$patch({
        accessToken: 'test-token',
        user: { id: 1, email: 'test@test.com', username: 'testuser', createdAt: '2026-01-01' }
      })

      const wrapper = mount(TheHeader, {
        global: { stubs: globalStubs }
      })

      const profileButton = wrapper.find('button[aria-label="프로필 메뉴"]')
      expect(profileButton.exists()).toBe(true)
      expect(profileButton.attributes('aria-label')).toBe('프로필 메뉴')
    })
  })
})
