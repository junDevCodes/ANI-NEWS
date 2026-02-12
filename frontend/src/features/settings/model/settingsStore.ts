/**
 * 설정 상태 관리 스토어
 *
 * 사용자 맞춤 지시사항, 응답 언어 등 AI 설정을 관리한다.
 * 프로필 데이터에서 설정 필드를 분리하여 관리하되,
 * 동일한 /auth/user API 엔드포인트를 사용한다.
 */
import { defineStore } from "pinia";
import { ref } from "vue";
import {
  fetchUserProfile,
  updateUserSettings,
} from "@/entities/user/api/userApi";
import type { UpdateSettingsPayload } from "@/entities/user/api/userApi";
import { getApiErrorMessage } from "@/shared/api/client";

export const useSettingsStore = defineStore("settings", () => {
  // ============================================
  // State
  // ============================================

  /** AI 맞춤 지시사항 */
  const customInstructions = ref("");
  /** 선호 응답 언어 */
  const responseLanguage = ref<"ko" | "en" | "auto">("ko");
  /** 로딩 상태 */
  const isLoading = ref(false);
  /** 저장 중 상태 */
  const isSaving = ref(false);
  /** 에러 메시지 */
  const error = ref<string | null>(null);
  /** 성공 메시지 (토스트용) */
  const successMessage = ref<string | null>(null);
  /** 초기 로드 완료 여부 */
  const isLoaded = ref(false);

  // ============================================
  // Actions
  // ============================================

  /**
   * 서버에서 현재 설정 로드
   */
  async function loadSettings(): Promise<void> {
    isLoading.value = true;
    error.value = null;

    try {
      const response = await fetchUserProfile();
      customInstructions.value = response.data.custom_instructions || "";
      responseLanguage.value = response.data.response_language || "ko";
      isLoaded.value = true;
    } catch (err) {
      error.value = getApiErrorMessage(err);
    } finally {
      isLoading.value = false;
    }
  }

  /** 성공 메시지 자동 소멸 타이머 */
  let successTimer: ReturnType<typeof setTimeout> | null = null;

  /**
   * 설정 저장
   */
  async function saveSettings(payload: UpdateSettingsPayload): Promise<boolean> {
    isSaving.value = true;
    error.value = null;
    successMessage.value = null;
    if (successTimer) {
      clearTimeout(successTimer);
      successTimer = null;
    }

    try {
      const response = await updateUserSettings(payload);
      customInstructions.value = response.data.custom_instructions || "";
      responseLanguage.value = response.data.response_language || "ko";
      successMessage.value = "설정이 저장되었습니다.";
      // 3초 후 성공 메시지 자동 소멸
      successTimer = setTimeout(() => {
        successMessage.value = null;
        successTimer = null;
      }, 3000);
      return true;
    } catch (err) {
      error.value = getApiErrorMessage(err);
      return false;
    } finally {
      isSaving.value = false;
    }
  }

  /**
   * 에러/성공 메시지 초기화
   */
  function clearMessages(): void {
    error.value = null;
    successMessage.value = null;
  }

  /**
   * 스토어 초기화
   */
  function reset(): void {
    if (successTimer) {
      clearTimeout(successTimer);
      successTimer = null;
    }
    customInstructions.value = "";
    responseLanguage.value = "ko";
    isLoading.value = false;
    isSaving.value = false;
    error.value = null;
    successMessage.value = null;
    isLoaded.value = false;
  }

  return {
    // State
    customInstructions,
    responseLanguage,
    isLoading,
    isSaving,
    error,
    successMessage,
    isLoaded,

    // Actions
    loadSettings,
    saveSettings,
    clearMessages,
    reset,
  };
});
