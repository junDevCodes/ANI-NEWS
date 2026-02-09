/**
 * TheFooter 컴포넌트 테스트
 */
import { describe, it, expect, beforeEach, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import { setActivePinia, createPinia } from 'pinia'
import TheFooter from '@/components/layout/TheFooter.vue'

// useTheme 모킹
vi.mock('@/composables/useTheme', () => ({
  useTheme: () => ({
    toggleTheme: vi.fn(),
    themeLabel: { value: '다크 모드로 전환' }
  })
}))

describe('TheFooter', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  describe('렌더링', () => {
    it('푸터가 렌더링되어야 한다', () => {
      const wrapper = mount(TheFooter)
      expect(wrapper.find('footer').exists()).toBe(true)
    })

    it('카테고리 링크가 표시되어야 한다', () => {
      const wrapper = mount(TheFooter)

      expect(wrapper.text()).toContain('정치')
      expect(wrapper.text()).toContain('경제')
      expect(wrapper.text()).toContain('사회')
      expect(wrapper.text()).toContain('IT/테크')
    })

    it('저작권 문구가 표시되어야 한다', () => {
      const wrapper = mount(TheFooter)
      // 실제 컴포넌트의 연도(2026)에 맞춰 검증
      expect(wrapper.text()).toContain('© 2026 ANI Intelligence')
    })

    it('다크모드 토글 버튼이 표시되어야 한다', () => {
      const wrapper = mount(TheFooter)
      const contrastIcon = wrapper.find('.material-symbols-outlined')
      expect(contrastIcon.text()).toBe('contrast')
    })
  })

  describe('카테고리 링크', () => {
    it('4개의 카테고리 링크가 있어야 한다', () => {
      const wrapper = mount(TheFooter)
      const links = wrapper.findAll('nav a')
      expect(links).toHaveLength(4)
    })

    it('카테고리 링크 클릭 시 categoryClick 이벤트를 emit해야 한다', async () => {
      const wrapper = mount(TheFooter)

      const links = wrapper.findAll('nav a')
      await links[0].trigger('click')

      expect(wrapper.emitted('categoryClick')).toBeTruthy()
    })

    it('categoryClick 이벤트에 카테고리 값이 포함되어야 한다', async () => {
      const wrapper = mount(TheFooter)

      const links = wrapper.findAll('nav a')
      await links[0].trigger('click') // 정치

      const emitted = wrapper.emitted('categoryClick')
      expect(emitted?.[0][0]).toBe('정치')
    })
  })

  describe('접근성', () => {
    it('nav 요소에 aria-label이 있어야 한다', () => {
      const wrapper = mount(TheFooter)
      expect(wrapper.find('nav').attributes('aria-label')).toBe('카테고리 바로가기')
    })

    it('다크모드 토글 버튼에 aria-label이 있어야 한다', () => {
      const wrapper = mount(TheFooter)
      const toggleButton = wrapper.find('button[type="button"]')
      expect(toggleButton.attributes('aria-label')).toBeDefined()
    })
  })

  describe('스타일', () => {
    it('저작권 텍스트에 작은 폰트 사이즈가 적용되어야 한다', () => {
      // 실제 컴포넌트에는 opacity 래퍼 클래스가 없으므로,
      // 저작권 텍스트의 스타일 적용 여부를 검증
      const wrapper = mount(TheFooter)
      const copyright = wrapper.find('p')
      expect(copyright.classes()).toContain('text-[12px]')
    })
  })
})
