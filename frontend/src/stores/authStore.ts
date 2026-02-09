import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import type { User, LoginRequest, RegisterRequest } from '@/types'
import { apiClient, getApiErrorMessage } from '@/services/api/client'
import { normalizeAuthPayload, normalizeAccessToken, normalizeRefreshToken } from '@/services/api/serializers'
import { logWarn } from '@/utils/logger'

const ACCESS_TOKEN_KEY = 'ani-access-token'
const REFRESH_TOKEN_KEY = 'ani-refresh-token'
const USER_KEY = 'ani-user'

export const useAuthStore = defineStore('auth', () => {
  // ============================================
  // 상태
  // ============================================

  const user = ref<User | null>(getStoredUser())
  const accessToken = ref<string | null>(localStorage.getItem(ACCESS_TOKEN_KEY))
  const refreshToken = ref<string | null>(localStorage.getItem(REFRESH_TOKEN_KEY))
  const isLoading = ref(false)
  const error = ref<string | null>(null)

  /** 로그인 모달 표시 여부 */
  const showLoginModal = ref(false)

  // ============================================
  // Computed
  // ============================================

  const isAuthenticated = computed(() => !!accessToken.value && !!user.value)
  const displayName = computed(() => user.value?.username ?? '게스트')
  const profileImageUrl = computed(() => user.value?.profileImageUrl ?? null)

  // ============================================
  // 모달 제어
  // ============================================

  /** 로그인 모달 열기 */
  function openLoginModal() {
    error.value = null
    showLoginModal.value = true
  }

  /** 로그인 모달 닫기 */
  function closeLoginModal() {
    error.value = null
    showLoginModal.value = false
  }

  // ============================================
  // 인증 액션
  // ============================================

  /** 이메일/비밀번호 로그인 */
  async function login(credentials: LoginRequest): Promise<boolean> {
    if (!credentials.email.trim() || !credentials.password.trim()) {
      error.value = '이메일과 비밀번호를 입력해 주세요.'
      return false
    }

    isLoading.value = true
    error.value = null

    try {
      const response = await apiClient.post('/api/v1/auth/login', credentials)
      const normalized = normalizeAuthPayload(response.data)
      if (!normalized) {
        throw new Error('로그인 응답 형식이 올바르지 않습니다.')
      }

      _setAuth(normalized.data)
      closeLoginModal()
      return true
    } catch (err) {
      error.value = getApiErrorMessage(err)
      return false
    } finally {
      isLoading.value = false
    }
  }

  /** 회원가입 (이메일 + 비밀번호만) */
  async function register(credentials: RegisterRequest): Promise<boolean> {
    isLoading.value = true
    error.value = null

    try {
      await apiClient.post('/api/v1/auth/register', credentials)
      return true
    } catch (err) {
      error.value = getApiErrorMessage(err)
      return false
    } finally {
      isLoading.value = false
    }
  }

  /** Google OAuth2 로그인 (authorization code 방식) */
  async function googleLogin(code: string): Promise<boolean> {
    isLoading.value = true
    error.value = null

    try {
      const response = await apiClient.post('/api/v1/auth/google', { code })
      const normalized = normalizeAuthPayload(response.data)
      if (!normalized) {
        throw new Error('Google 로그인 응답 형식이 올바르지 않습니다.')
      }

      _setAuth(normalized.data)
      closeLoginModal()
      return true
    } catch (err) {
      error.value = getApiErrorMessage(err)
      return false
    } finally {
      isLoading.value = false
    }
  }

  /** 로그아웃 */
  async function logout(): Promise<void> {
    try {
      if (accessToken.value && refreshToken.value) {
        await apiClient.post('/api/v1/auth/logout', {
          refresh_token: refreshToken.value
        })
      }
    } catch (err) {
      logWarn('로그아웃 API 호출에 실패했습니다.', { reason: getApiErrorMessage(err) })
    } finally {
      clearAuth()
    }
  }

  /** 토큰 갱신 */
  async function refreshAccessToken(): Promise<boolean> {
    if (!refreshToken.value) {
      clearAuth()
      return false
    }

    try {
      const response = await apiClient.post('/api/v1/auth/token/refresh', {
        refresh_token: refreshToken.value
      })
      const newToken = normalizeAccessToken(response.data)
      if (!newToken) {
        clearAuth()
        return false
      }
      accessToken.value = newToken
      localStorage.setItem(ACCESS_TOKEN_KEY, newToken)

      // 토큰 로테이션 대응: 새 refresh_token도 저장
      const newRefresh = normalizeRefreshToken(response.data)
      if (newRefresh) {
        refreshToken.value = newRefresh
        localStorage.setItem(REFRESH_TOKEN_KEY, newRefresh)
      }

      return true
    } catch {
      clearAuth()
      return false
    }
  }

  // ============================================
  // 내부 헬퍼
  // ============================================

  /** 인증 정보를 상태와 localStorage에 저장 */
  function _setAuth(data: { user: User; accessToken: string; refreshToken: string }) {
    user.value = data.user
    accessToken.value = data.accessToken
    refreshToken.value = data.refreshToken
    localStorage.setItem(ACCESS_TOKEN_KEY, data.accessToken)
    localStorage.setItem(REFRESH_TOKEN_KEY, data.refreshToken)
    localStorage.setItem(USER_KEY, JSON.stringify(data.user))
  }

  /** 인증 정보 초기화 */
  function clearAuth(): void {
    user.value = null
    accessToken.value = null
    refreshToken.value = null
    error.value = null
    localStorage.removeItem(ACCESS_TOKEN_KEY)
    localStorage.removeItem(REFRESH_TOKEN_KEY)
    localStorage.removeItem(USER_KEY)
  }

  /** localStorage에서 사용자 정보 복원 */
  function getStoredUser(): User | null {
    const stored = localStorage.getItem(USER_KEY)
    if (!stored) {
      return null
    }
    try {
      const parsed = JSON.parse(stored) as User
      if (typeof parsed?.id === 'number' && typeof parsed?.email === 'string' && typeof parsed?.username === 'string') {
        return parsed
      }
      return null
    } catch {
      return null
    }
  }

  return {
    user,
    accessToken,
    refreshToken,
    isLoading,
    error,
    showLoginModal,
    isAuthenticated,
    displayName,
    profileImageUrl,
    openLoginModal,
    closeLoginModal,
    login,
    register,
    googleLogin,
    logout,
    refreshAccessToken,
    clearAuth
  }
})
