/**
 * 프로필 상태 관리 스토어
 */
import { defineStore } from "pinia";
import { computed, ref } from "vue";
import type { ProfileResponse } from "./types";
import {
  fetchUserProfile,
  updateUserProfile,
} from "@/entities/user/api/userApi";
import { getApiErrorMessage } from "@/shared/api/client";

export const useProfileStore = defineStore("profile", () => {
  // ============================================
  // State
  // ============================================

  const profile = ref<ProfileResponse | null>(null);
  const isLoading = ref(false);
  const error = ref<string | null>(null);

  // ============================================
  // Computed
  // ============================================

  /** 사용자 닉네임 */
  const displayName = computed(() => profile.value?.data?.nickname ?? null);

  /** 프로필 이미지 URL (현재는 null, 추후 구현 가능) */
  const profileImageUrl = computed(() => null);

  // ============================================
  // Actions
  // ============================================

  /**
   * 프로필 데이터 로드
   */
  async function loadProfile(): Promise<void> {
    isLoading.value = true;
    error.value = null;

    try {
      const data = await fetchUserProfile();
      profile.value = data;
    } catch (err) {
      error.value = getApiErrorMessage(err);
      profile.value = null;
    } finally {
      isLoading.value = false;
    }
  }

  /**
   * 닉네임 업데이트
   */
  async function updateNickname(newNickname: string): Promise<void> {
    if (!profile.value) return;

    const trimmed = newNickname.trim();
    if (!trimmed) {
      error.value = "닉네임을 입력해주세요.";
      return;
    }

    isLoading.value = true;
    error.value = null;

    try {
      profile.value = await updateUserProfile({ nickname: trimmed });
    } catch (err) {
      error.value = getApiErrorMessage(err);
    } finally {
      isLoading.value = false;
    }
  }

  /** 관리자 여부 */
  const isAdmin = computed(() => profile.value?.data?.role === "admin");

  /**
   * 스토어 초기화
   */
  function reset(): void {
    profile.value = null;
    isLoading.value = false;
    error.value = null;
  }

  return {
    // State
    data: profile.value,
    isLoading,
    error,

    // Computed
    profile,
    displayName,
    profileImageUrl,
    isAdmin,

    // Actions
    loadProfile,
    updateNickname,
    reset,
  };
});
