import { normalizeAuthPayload } from "@/entities/auth/lib/mappers";
import { apiClient, getApiErrorMessage } from "@/shared/api/client";
import { logWarn } from "@/shared/lib/logger";
import { defineStore } from "pinia";
import { computed, ref } from "vue";
import { useProfileStore } from "@/features/profile";

const ACCESS_TOKEN_KEY = "ani-access-token";
const REFRESH_TOKEN_KEY = "ani-refresh-token";

export const useAuthStore = defineStore("auth", () => {
  // ============================================
  // 상태
  // ============================================

  const accessToken = ref<string | null>(
    localStorage.getItem(ACCESS_TOKEN_KEY),
  );
  const refreshToken = ref<string | null>(
    localStorage.getItem(REFRESH_TOKEN_KEY),
  );
  const isLoading = ref(false);
  const error = ref<string | null>(null);

  /** 로그인 모달 표시 여부 */
  const showLoginModal = ref(false);

  // API 인터셉터에서 토큰 갱신 실패 시 reactive 상태를 동기화한다.
  // (client.ts ↔ authStore 순환 의존 방지를 위해 커스텀 이벤트 사용)
  if (typeof window !== "undefined") {
    window.addEventListener("auth:token-expired", () => {
      accessToken.value = null;
      refreshToken.value = null;
      error.value = null;
    });
  }

  // ============================================
  // Computed
  // ============================================

  const isAuthenticated = computed(() => !!accessToken.value);

  // ============================================
  // 모달 제어
  // ============================================

  /** 로그인 모달 열기 */
  function openLoginModal() {
    error.value = null;
    showLoginModal.value = true;
  }

  /** 로그인 모달 닫기 */
  function closeLoginModal() {
    error.value = null;
    showLoginModal.value = false;
  }

  // ============================================
  // 인증 액션
  // ============================================

  /** Google OAuth2 로그인 (authorization code 방식) */
  async function googleLogin(code: string): Promise<boolean> {
    isLoading.value = true;
    error.value = null;

    try {
      const response = await apiClient.post("/auth/google", { code });
      const normalized = normalizeAuthPayload(response.data);
      if (!normalized) {
        throw new Error("Google 로그인 응답 형식이 올바르지 않습니다.");
      }

      _setAuth(normalized.data);

      // 로그인 성공 후 프로필 데이터 로드
      const profileStore = useProfileStore();
      await profileStore.loadProfile();

      // 로그인 성공 → 인증 상태 변경 이벤트 발행 (탐색 피드 갱신 등)
      window.dispatchEvent(new CustomEvent("auth:state-changed"));

      closeLoginModal();
      return true;
    } catch (err) {
      error.value = getApiErrorMessage(err);
      return false;
    } finally {
      isLoading.value = false;
    }
  }

  /** 로그아웃 */
  async function logout(): Promise<void> {
    try {
      if (accessToken.value && refreshToken.value) {
        await apiClient.post("/auth/logout", {
          refresh_token: refreshToken.value,
        });
      }
    } catch (err) {
      logWarn("로그아웃 API 호출에 실패했습니다.", {
        reason: getApiErrorMessage(err),
      });
    } finally {
      clearAuth();
      // 로그아웃 → 인증 상태 변경 이벤트 발행 (탐색 피드 갱신 등)
      window.dispatchEvent(new CustomEvent("auth:state-changed"));
    }
  }

  // ============================================
  // 내부 헬퍼
  // ============================================

  /** 인증 정보를 상태와 localStorage에 저장 (토큰만 저장) */
  function _setAuth(data: { accessToken: string; refreshToken: string }) {
    accessToken.value = data.accessToken;
    refreshToken.value = data.refreshToken;
    localStorage.setItem(ACCESS_TOKEN_KEY, data.accessToken);
    localStorage.setItem(REFRESH_TOKEN_KEY, data.refreshToken);
  }

  /** 인증 정보 초기화 */
  function clearAuth(): void {
    accessToken.value = null;
    refreshToken.value = null;
    error.value = null;
    localStorage.removeItem(ACCESS_TOKEN_KEY);
    localStorage.removeItem(REFRESH_TOKEN_KEY);
  }

  return {
    accessToken,
    refreshToken,
    isLoading,
    error,
    showLoginModal,
    isAuthenticated,
    openLoginModal,
    closeLoginModal,
    googleLogin,
    logout,
    clearAuth,
  };
});
