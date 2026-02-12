/**
 * TheHeader 컴포넌트 테스트
 */
import TheHeader from "@/shared/ui/TheHeader.vue";
import { useAuthStore } from "@/entities/auth/model/authStore";
import { useProfileStore } from "@/features/profile";
import { mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";

// vue-router 모킹 (컴포넌트 내부의 useRouter 호출을 대체)
const mockPush = vi.fn();
vi.mock("vue-router", () => ({
  useRouter: () => ({
    push: mockPush,
  }),
}));

// 컴포넌트 스텁
const globalStubs = {
  IconButton: {
    template: "<button @click=\"$emit('click')\"><slot /></button>",
    props: ["icon", "size", "variant", "ariaLabel"],
  },
  Avatar: {
    template: '<div class="avatar"><slot /></div>',
    props: ["src", "alt", "size"],
  },
  Tooltip: {
    template: "<div><slot /></div>",
    props: ["content", "position", "arrowAlign"],
  },
};

describe("TheHeader", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
    mockPush.mockClear();
  });

  describe("렌더링", () => {
    it("헤더가 렌더링되어야 한다", () => {
      const wrapper = mount(TheHeader, {
        global: { stubs: globalStubs },
      });

      expect(wrapper.find("header").exists()).toBe(true);
    });

    it("로고가 표시되어야 한다", () => {
      const wrapper = mount(TheHeader, {
        global: { stubs: globalStubs },
      });

      expect(wrapper.text()).toContain("ANI");
    });

    it("로고 아이콘이 표시되어야 한다", () => {
      const wrapper = mount(TheHeader, {
        global: { stubs: globalStubs },
      });

      const logoIcon = wrapper.find(".material-symbols-outlined");
      expect(logoIcon.exists()).toBe(true);
      expect(logoIcon.text()).toBe("query_stats");
    });

    it("프로필 영역이 표시되어야 한다", () => {
      // 인증 상태에서만 프로필 영역이 표시됨
      const authStore = useAuthStore();
      const profileStore = useProfileStore();

      authStore.$patch({
        accessToken: "test-token",
      });

      profileStore.$patch({
        profile: {
          success: true,
          data: {
            id: 1,
            email: "test@test.com",
            nickname: "testuser",
            role: "user" as const,
            date_joined: "2026-01-01",
          },
          meta: {
            request_id: "test-id",
            timestamp: "2026-01-01",
          },
          message: "ok",
        },
      });

      const wrapper = mount(TheHeader, {
        global: { stubs: globalStubs },
      });

      expect(wrapper.find(".avatar").exists()).toBe(true);
    });
  });

  describe("접근성", () => {
    it("로고 버튼이 클릭 가능해야 한다", () => {
      const wrapper = mount(TheHeader, {
        global: { stubs: globalStubs },
      });

      const logoButton = wrapper.find("button");
      expect(logoButton.attributes("type")).toBe("button");
    });

    it("프로필 버튼에 aria-label이 있어야 한다", () => {
      // 인증 상태에서 프로필 버튼이 표시됨
      const authStore = useAuthStore();
      const profileStore = useProfileStore();

      authStore.$patch({
        accessToken: "test-token",
      });

      profileStore.$patch({
        profile: {
          success: true,
          data: {
            id: 1,
            email: "test@test.com",
            nickname: "testuser",
            role: "user" as const,
            date_joined: "2026-01-01",
          },
          meta: {
            request_id: "test-id",
            timestamp: "2026-01-01",
          },
          message: "ok",
        },
      });

      const wrapper = mount(TheHeader, {
        global: { stubs: globalStubs },
      });

      const profileButton = wrapper.find('button[aria-label="프로필 메뉴"]');
      expect(profileButton.exists()).toBe(true);
      expect(profileButton.attributes("aria-label")).toBe("프로필 메뉴");
    });
  });
});
