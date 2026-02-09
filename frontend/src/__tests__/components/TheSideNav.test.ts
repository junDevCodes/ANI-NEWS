/**
 * TheSideNav 컴포넌트 테스트
 */
import { describe, it, expect, beforeEach } from 'vitest'
import { mount } from '@vue/test-utils'
import { setActivePinia, createPinia } from 'pinia'
import { useAuthStore } from '@/stores/authStore'
import TheSideNav from '@/components/layout/TheSideNav.vue'

describe('TheSideNav', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    // 인증된 상태로 설정하여 모든 네비게이션 아이템(홈, 탐색, 히스토리)이 표시되도록 함
    const authStore = useAuthStore()
    authStore.$patch({
      accessToken: 'test-token',
      user: { id: 1, email: 'test@test.com', username: 'testuser', createdAt: '2026-01-01' }
    })
  })

  describe('렌더링', () => {
    it('데스크톱/모바일 네비게이션이 렌더링되어야 한다', () => {
      const wrapper = mount(TheSideNav)
      const navs = wrapper.findAll('nav')
      expect(navs).toHaveLength(2)
    })

    it('데스크톱과 모바일 각각 3개씩, 총 6개의 네비게이션 버튼이 있어야 한다', () => {
      const wrapper = mount(TheSideNav)
      const buttons = wrapper.findAll('button')
      expect(buttons).toHaveLength(6)
    })

    it('홈, 탐색, 히스토리 아이콘이 모두 표시되어야 한다', () => {
      const wrapper = mount(TheSideNav)
      const text = wrapper.text()
      expect(text).toContain('home')
      expect(text).toContain('explore')
      expect(text).toContain('history')
    })
  })

  describe('스타일', () => {
    it('데스크톱 nav는 fixed와 hidden/lg:flex 클래스를 가져야 한다', () => {
      const wrapper = mount(TheSideNav)
      const desktopNav = wrapper.findAll('nav')[0]
      expect(desktopNav.classes()).toContain('fixed')
      expect(desktopNav.classes()).toContain('hidden')
      expect(desktopNav.classes()).toContain('lg:flex')
    })
  })

  describe('활성 상태', () => {
    it('기본 activeId는 home이어야 한다', () => {
      const wrapper = mount(TheSideNav)
      const desktopButtons = wrapper.findAll('nav')[0].findAll('button')
      expect(desktopButtons[0].classes()).toContain('bg-slate-100')
    })

    it('activeId가 explore면 탐색 버튼이 활성화되어야 한다', () => {
      const wrapper = mount(TheSideNav, {
        props: { activeId: 'explore' }
      })
      const desktopButtons = wrapper.findAll('nav')[0].findAll('button')
      expect(desktopButtons[1].classes()).toContain('bg-slate-100')
    })
  })

  describe('이벤트', () => {
    it('버튼 클릭 시 navigate 이벤트를 emit해야 한다', async () => {
      const wrapper = mount(TheSideNav)
      const firstDesktopButton = wrapper.findAll('nav')[0].findAll('button')[0]
      await firstDesktopButton.trigger('click')
      expect(wrapper.emitted('navigate')).toBeTruthy()
    })

    it('navigate 이벤트 payload는 NavItem이어야 한다', async () => {
      const wrapper = mount(TheSideNav)
      const firstDesktopButton = wrapper.findAll('nav')[0].findAll('button')[0]
      await firstDesktopButton.trigger('click')

      const emitted = wrapper.emitted('navigate')
      expect(emitted?.[0][0]).toMatchObject({
        id: 'home',
        icon: 'home',
        to: '/'
      })
    })
  })

  describe('접근성', () => {
    it('모든 버튼은 aria-label을 가져야 한다', () => {
      const wrapper = mount(TheSideNav)
      const desktopButtons = wrapper.findAll('nav')[0].findAll('button')
      expect(desktopButtons[0].attributes('aria-label')).toBe('홈')
      expect(desktopButtons[1].attributes('aria-label')).toBe('탐색')
      expect(desktopButtons[2].attributes('aria-label')).toBe('히스토리')
    })
  })
})
