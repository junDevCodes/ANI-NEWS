import { useAuthStore } from "@/entities/auth/model/authStore";
import { useProfileStore } from "@/features/profile";
import { TheSideNav } from "@/shared/ui";
import { mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";

const mockPush = vi.fn();
vi.mock("vue-router", () => ({
  useRouter: () => ({
    push: mockPush,
  }),
  useRoute: () => ({
    path: "/test-no-match",
  }),
}));

describe("TheSideNav", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
    mockPush.mockClear();
    Object.defineProperty(window, "innerWidth", {
      configurable: true,
      writable: true,
      value: 1280,
    });

    const authStore = useAuthStore();
    authStore.$patch({
      accessToken: "test-token",
    });

    const profileStore = useProfileStore();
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
  });

  it("renders a single navigation container for current viewport", () => {
    const wrapper = mount(TheSideNav);
    expect(wrapper.findAll("nav")).toHaveLength(1);
  });

  it("renders 4 buttons for authenticated user", () => {
    const wrapper = mount(TheSideNav);
    expect(wrapper.findAll("button")).toHaveLength(4);
  });

  it("contains home/explore/chat/analytics icons", () => {
    const wrapper = mount(TheSideNav);
    const text = wrapper.text();

    expect(text).toContain("home");
    expect(text).toContain("explore");
    expect(text).toContain("chat");
    expect(text).toContain("query_stats");
  });

  it("사이드바의 기본값은 모든 버튼이 선택되지 않은 상태이다.", () => {
    const wrapper = mount(TheSideNav);
    const desktopButtons = wrapper.findAll("nav")[0].findAll("button");

    for (let i = 0; i < desktopButtons.length; i++) {
      expect(desktopButtons[i].classes()).not.toContain("bg-slate-100");
    }
  });

  it("activates analytics item when activeId is analytics", () => {
    const wrapper = mount(TheSideNav, {
      props: { activeId: "analytics" },
    });
    const desktopButtons = wrapper.findAll("nav")[0].findAll("button");

    expect(desktopButtons[3].classes()).toContain("bg-slate-100");
  });

  it("navigates to analytics when analytics button is clicked", async () => {
    const wrapper = mount(TheSideNav, {
      props: { activeId: "analytics" },
    });
    const desktopButtons = wrapper.findAll("nav")[0].findAll("button");

    await desktopButtons[3].trigger("click");

    expect(mockPush).toHaveBeenCalledWith("/analytics");
  });
});
