import { useAuthStore } from "@/entities/auth/model/store";
import { TheSideNav } from "@/shared/ui";
import { mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";

const mockPush = vi.fn();
vi.mock("vue-router", () => ({
  useRouter: () => ({
    push: mockPush,
  }),
}));

describe("TheSideNav", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
    mockPush.mockClear();

    const authStore = useAuthStore();
    authStore.$patch({
      accessToken: "test-token",
      user: {
        id: 1,
        email: "test@test.com",
        username: "testuser",
        createdAt: "2026-01-01",
      },
    });
  });

  it("renders desktop and mobile navigation containers", () => {
    const wrapper = mount(TheSideNav);
    expect(wrapper.findAll("nav")).toHaveLength(2);
  });

  it("renders 8 buttons for authenticated user (4 per nav)", () => {
    const wrapper = mount(TheSideNav);
    expect(wrapper.findAll("button")).toHaveLength(8);
  });

  it("contains home/explore/chat/analytics icons", () => {
    const wrapper = mount(TheSideNav);
    const text = wrapper.text();

    expect(text).toContain("home");
    expect(text).toContain("explore");
    expect(text).toContain("chat");
    expect(text).toContain("query_stats");
  });

  it("uses home as default active item", () => {
    const wrapper = mount(TheSideNav);
    const desktopButtons = wrapper.findAll("nav")[0].findAll("button");

    expect(desktopButtons[0].classes()).toContain("bg-slate-100");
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
