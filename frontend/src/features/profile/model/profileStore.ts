/**
 * 프로필 상태 관리 스토어
 */
import { defineStore } from "pinia";
import { computed, ref } from "vue";
import type { ProfileData } from "./types";

export const useProfileStore = defineStore("profile", () => {
  // ============================================
  // State
  // ============================================

  const data = ref<ProfileData | null>(null);
  const isLoading = ref(false);
  const error = ref<string | null>(null);

  // ============================================
  // Computed
  // ============================================

  const profile = computed(() => data.value);

  // ============================================
  // Actions
  // ============================================

  /**
   * 프로필 데이터 로드 (현재는 목 데이터)
   */
  async function loadProfile(): Promise<void> {
    isLoading.value = true;
    error.value = null;

    try {
      // 목 데이터로 시뮬레이션
      await new Promise((resolve) => setTimeout(resolve, 500));

      data.value = {
        id: 1,
        email: "user@example.com",
        nickname: "투자왕김철수",
        role: "user",
        date_joined: "2025-12-01T10:30:00Z",
      };
    } catch (err) {
      error.value =
        err instanceof Error ? err.message : "프로필을 불러올 수 없습니다.";
    } finally {
      isLoading.value = false;
    }
  }

  /**
   * 닉네임 업데이트 (현재는 로컬 상태만 업데이트)
   */
  async function updateNickname(newNickname: string): Promise<void> {
    if (!data.value) return;

    const trimmed = newNickname.trim();
    if (!trimmed) {
      error.value = "닉네임을 입력해주세요.";
      return;
    }

    isLoading.value = true;
    error.value = null;

    try {
      // API 호출 시뮬레이션
      await new Promise((resolve) => setTimeout(resolve, 300));

      // 로컬 상태 업데이트
      data.value = {
        ...data.value,
        nickname: trimmed,
      };
    } catch (err) {
      error.value =
        err instanceof Error ? err.message : "닉네임을 변경할 수 없습니다.";
    } finally {
      isLoading.value = false;
    }
  }

  /**
   * 스토어 초기화
   */
  function reset(): void {
    data.value = null;
    isLoading.value = false;
    error.value = null;
  }

  return {
    // State
    data,
    isLoading,
    error,

    // Computed
    profile,

    // Actions
    loadProfile,
    updateNickname,
    reset,
  };
});
