<script setup lang="ts">
/**
 * LoginModal 컴포넌트
 * 로그인/회원가입 모달 (glassmorphism 디자인)
 * 로그인 탭: 이메일+비밀번호 + Google OAuth (커스텀 버튼 + initCodeClient)
 * 회원가입 탭: 이메일+비밀번호+비밀번호확인
 */
import { ref, watch, nextTick } from 'vue'
import { useAuthStore } from '@/stores/authStore'

// ============================================
// Store 연결
// ============================================

const authStore = useAuthStore()

// ============================================
// 반응형 상태
// ============================================

/** 현재 탭: 'login' | 'register' */
const activeTab = ref<'login' | 'register'>('login')

// 로그인 폼
const loginEmail = ref('')
const loginPassword = ref('')
const showLoginPassword = ref(false)

// 회원가입 폼
const registerEmail = ref('')
const registerPassword = ref('')
const registerPasswordConfirm = ref('')
const showRegisterPassword = ref(false)

/** 회원가입 성공 메시지 */
const registerSuccess = ref(false)

/** Google GIS 스크립트 로드 상태 */
const isGoogleReady = ref(false)

/** Google OAuth2 코드 클라이언트 */
let googleCodeClient: GoogleCodeClient | null = null

// ============================================
// Google OAuth2 타입 (initCodeClient 방식)
// ============================================

interface GoogleCodeClient {
  requestCode: () => void
}

interface GoogleCodeResponse {
  code: string
  error?: string
}

// ============================================
// 탭 전환 시 에러/폼 초기화
// ============================================

watch(activeTab, () => {
  authStore.error = null
  registerSuccess.value = false
})

// ============================================
// 메서드
// ============================================

/** 모달 닫기 */
function close() {
  authStore.closeLoginModal()
  resetForms()
}

/** 폼 초기화 */
function resetForms() {
  loginEmail.value = ''
  loginPassword.value = ''
  registerEmail.value = ''
  registerPassword.value = ''
  registerPasswordConfirm.value = ''
  registerSuccess.value = false
  activeTab.value = 'login'
}

/** 오버레이 클릭 시 닫기 */
function handleOverlayClick(e: MouseEvent) {
  if (e.target === e.currentTarget) {
    close()
  }
}

/** 로그인 제출 */
async function handleLogin() {
  await authStore.login({
    email: loginEmail.value,
    password: loginPassword.value
  })
}

/** 회원가입 제출 */
async function handleRegister() {
  const success = await authStore.register({
    email: registerEmail.value,
    password: registerPassword.value,
    password_confirm: registerPasswordConfirm.value
  })
  if (success) {
    registerSuccess.value = true
    // 1.5초 후 로그인 탭으로 전환
    setTimeout(() => {
      loginEmail.value = registerEmail.value
      registerEmail.value = ''
      registerPassword.value = ''
      registerPasswordConfirm.value = ''
      registerSuccess.value = false
      activeTab.value = 'login'
    }, 1500)
  }
}

// ============================================
// Google OAuth2 (initCodeClient 팝업 방식)
// ============================================

/** Google 인가 코드 수신 콜백 */
function handleGoogleCodeCallback(response: GoogleCodeResponse) {
  if (response.error || !response.code) {
    authStore.error = 'Google 로그인이 취소되었습니다.'
    return
  }
  // 인가 코드를 백엔드로 전송
  authStore.googleLogin(response.code)
}

/** GIS OAuth2 스크립트 로드 및 코드 클라이언트 초기화 */
function initGoogleCodeClient() {
  const clientId = import.meta.env.VITE_GOOGLE_CLIENT_ID
  if (!clientId || typeof window === 'undefined') return

  // 이미 초기화되었으면 건너뜀
  if (googleCodeClient) {
    isGoogleReady.value = true
    return
  }

  // google.accounts.oauth2가 이미 로드되었으면 초기화
  if ((window as any).google?.accounts?.oauth2) {
    googleCodeClient = (window as any).google.accounts.oauth2.initCodeClient({
      client_id: clientId,
      scope: 'openid email profile',
      ux_mode: 'popup',
      callback: handleGoogleCodeCallback,
    })
    isGoogleReady.value = true
    return
  }

  // GIS 스크립트 로드
  if (document.querySelector('script[src*="accounts.google.com/gsi/client"]')) {
    // 스크립트 태그가 이미 있으면 로드 완료 대기
    const checkInterval = setInterval(() => {
      if ((window as any).google?.accounts?.oauth2) {
        clearInterval(checkInterval)
        googleCodeClient = (window as any).google.accounts.oauth2.initCodeClient({
          client_id: clientId,
          scope: 'openid email profile',
          ux_mode: 'popup',
          callback: handleGoogleCodeCallback,
        })
        isGoogleReady.value = true
      }
    }, 100)
    // 5초 후 타임아웃
    setTimeout(() => clearInterval(checkInterval), 5000)
    return
  }

  const script = document.createElement('script')
  script.src = 'https://accounts.google.com/gsi/client'
  script.async = true
  script.defer = true
  script.onload = () => {
    googleCodeClient = (window as any).google.accounts.oauth2.initCodeClient({
      client_id: clientId,
      scope: 'openid email profile',
      ux_mode: 'popup',
      callback: handleGoogleCodeCallback,
    })
    isGoogleReady.value = true
  }
  document.head.appendChild(script)
}

/** Google 로그인 버튼 클릭 핸들러 */
function handleGoogleLoginClick() {
  if (googleCodeClient) {
    googleCodeClient.requestCode()
  } else {
    // 아직 로드 안됐으면 초기화 시도 후 재클릭 안내
    initGoogleCodeClient()
    authStore.error = 'Google 로그인을 준비 중입니다. 잠시 후 다시 시도해 주세요.'
  }
}

// 모달이 열릴 때 Google Code Client 초기화
watch(() => authStore.showLoginModal, (isOpen) => {
  if (isOpen) {
    nextTick(() => {
      initGoogleCodeClient()
    })
  }
})
</script>

<template>
  <Teleport to="body">
    <Transition name="modal-overlay">
      <div
        v-if="authStore.showLoginModal"
        class="fixed inset-0 z-[100] flex items-center justify-center px-4"
        @click="handleOverlayClick"
      >
        <!-- 배경 오버레이 -->
        <div class="absolute inset-0 bg-black/40 backdrop-blur-sm" />

        <!-- 모달 카드 -->
        <Transition name="modal-content">
          <div
            v-if="authStore.showLoginModal"
            class="relative glass-panel rounded-2xl p-8 w-full max-w-md shadow-xl overflow-y-auto max-h-[90vh]"
          >
            <!-- 닫기 버튼 -->
            <button
              type="button"
              class="absolute top-4 right-4 p-1.5 rounded-lg text-slate-400 hover:text-slate-900 dark:hover:text-white hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors z-10"
              aria-label="닫기"
              @click="close"
            >
              <span class="material-symbols-outlined text-xl">close</span>
            </button>

            <!-- 모달 콘텐츠 (space-y를 이 div에서 관리) -->
            <div class="space-y-5">
              <!-- 로고 -->
              <div class="flex items-center gap-2.5 justify-center">
                <div class="w-9 h-9 bg-slate-900 dark:bg-white rounded-lg flex items-center justify-center text-white dark:text-slate-900">
                  <span class="material-symbols-outlined text-[24px] font-bold">query_stats</span>
                </div>
                <span class="text-2xl font-black tracking-tighter text-slate-900 dark:text-white">ANI</span>
              </div>

              <!-- 탭 전환 -->
              <div class="flex rounded-lg bg-slate-100 dark:bg-slate-800 p-1">
                <button
                  type="button"
                  :class="[
                    'flex-1 py-2 text-sm font-medium rounded-md transition-colors',
                    activeTab === 'login'
                      ? 'bg-white dark:bg-slate-700 text-slate-900 dark:text-white shadow-sm'
                      : 'text-slate-500 dark:text-slate-400 hover:text-slate-700 dark:hover:text-slate-300'
                  ]"
                  @click="activeTab = 'login'"
                >
                  로그인
                </button>
                <button
                  type="button"
                  :class="[
                    'flex-1 py-2 text-sm font-medium rounded-md transition-colors',
                    activeTab === 'register'
                      ? 'bg-white dark:bg-slate-700 text-slate-900 dark:text-white shadow-sm'
                      : 'text-slate-500 dark:text-slate-400 hover:text-slate-700 dark:hover:text-slate-300'
                  ]"
                  @click="activeTab = 'register'"
                >
                  회원가입
                </button>
              </div>

              <!-- 에러 메시지 -->
              <div
                v-if="authStore.error"
                class="bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-lg px-4 py-3 text-sm text-red-600 dark:text-red-400"
              >
                {{ authStore.error }}
              </div>

              <!-- 회원가입 성공 메시지 -->
              <div
                v-if="registerSuccess"
                class="bg-green-50 dark:bg-green-900/20 border border-green-200 dark:border-green-800 rounded-lg px-4 py-3 text-sm text-green-600 dark:text-green-400"
              >
                회원가입이 완료되었습니다. 로그인해 주세요.
              </div>

              <!-- ===== 로그인 탭 ===== -->
              <div v-if="activeTab === 'login'" class="space-y-5">
                <form class="space-y-4" @submit.prevent="handleLogin">
                  <!-- 이메일 -->
                  <div class="space-y-1.5">
                    <label for="login-email" class="block text-sm font-medium text-slate-700 dark:text-slate-300">
                      이메일
                    </label>
                    <div class="glass-input rounded-lg flex items-center px-3">
                      <span class="material-symbols-outlined text-slate-400 text-xl mr-2">mail</span>
                      <input
                        id="login-email"
                        v-model="loginEmail"
                        type="email"
                        placeholder="이메일을 입력해 주세요"
                        autocomplete="email"
                        required
                        class="w-full py-2.5 bg-transparent outline-none text-slate-900 dark:text-white placeholder-slate-400"
                      />
                    </div>
                  </div>

                  <!-- 비밀번호 -->
                  <div class="space-y-1.5">
                    <label for="login-password" class="block text-sm font-medium text-slate-700 dark:text-slate-300">
                      비밀번호
                    </label>
                    <div class="glass-input rounded-lg flex items-center px-3">
                      <span class="material-symbols-outlined text-slate-400 text-xl mr-2">lock</span>
                      <input
                        id="login-password"
                        v-model="loginPassword"
                        :type="showLoginPassword ? 'text' : 'password'"
                        placeholder="비밀번호를 입력해 주세요"
                        autocomplete="current-password"
                        required
                        class="w-full py-2.5 bg-transparent outline-none text-slate-900 dark:text-white placeholder-slate-400"
                      />
                      <button
                        type="button"
                        class="text-slate-400 hover:text-slate-600 dark:hover:text-slate-300 transition-colors"
                        tabindex="-1"
                        @click="showLoginPassword = !showLoginPassword"
                      >
                        <span class="material-symbols-outlined text-xl">
                          {{ showLoginPassword ? 'visibility_off' : 'visibility' }}
                        </span>
                      </button>
                    </div>
                  </div>

                  <!-- 로그인 버튼 -->
                  <button
                    type="submit"
                    :disabled="authStore.isLoading"
                    class="w-full py-2.5 rounded-lg bg-slate-900 dark:bg-white text-white dark:text-slate-900 font-semibold text-sm hover:bg-slate-800 dark:hover:bg-slate-100 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
                  >
                    <span v-if="authStore.isLoading" class="flex items-center justify-center gap-2">
                      <span class="material-symbols-outlined animate-spin text-lg">progress_activity</span>
                      로그인 중...
                    </span>
                    <span v-else>로그인</span>
                  </button>
                </form>

                <!-- 구분선 -->
                <div class="flex items-center gap-3">
                  <div class="flex-1 h-px bg-slate-200 dark:bg-slate-700" />
                  <span class="text-xs text-slate-400 dark:text-slate-500">또는</span>
                  <div class="flex-1 h-px bg-slate-200 dark:bg-slate-700" />
                </div>

                <!-- Google 로그인 버튼 (커스텀 디자인) -->
                <button
                  type="button"
                  :disabled="authStore.isLoading"
                  class="w-full py-2.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-700 dark:text-slate-300 font-medium text-sm hover:bg-slate-50 dark:hover:bg-slate-700 transition-colors disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center gap-3"
                  @click="handleGoogleLoginClick"
                >
                  <!-- Google 로고 SVG -->
                  <svg width="18" height="18" viewBox="0 0 48 48" xmlns="http://www.w3.org/2000/svg">
                    <path fill="#EA4335" d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5z"/>
                    <path fill="#4285F4" d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.78 7.18l7.73 6c4.51-4.18 7.09-10.36 7.09-17.65z"/>
                    <path fill="#FBBC05" d="M10.53 28.59c-.48-1.45-.76-2.99-.76-4.59s.27-3.14.76-4.59l-7.98-6.19C.92 16.46 0 20.12 0 24c0 3.88.92 7.54 2.56 10.78l7.97-6.19z"/>
                    <path fill="#34A853" d="M24 48c6.48 0 11.93-2.13 15.89-5.81l-7.73-6c-2.15 1.45-4.92 2.3-8.16 2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z"/>
                  </svg>
                  <span>Google로 로그인</span>
                </button>
              </div>

              <!-- ===== 회원가입 탭 ===== -->
              <div v-if="activeTab === 'register'" class="space-y-4">
                <form class="space-y-4" @submit.prevent="handleRegister">
                  <!-- 이메일 -->
                  <div class="space-y-1.5">
                    <label for="register-email" class="block text-sm font-medium text-slate-700 dark:text-slate-300">
                      이메일
                    </label>
                    <div class="glass-input rounded-lg flex items-center px-3">
                      <span class="material-symbols-outlined text-slate-400 text-xl mr-2">mail</span>
                      <input
                        id="register-email"
                        v-model="registerEmail"
                        type="email"
                        placeholder="이메일을 입력해 주세요"
                        autocomplete="email"
                        required
                        class="w-full py-2.5 bg-transparent outline-none text-slate-900 dark:text-white placeholder-slate-400"
                      />
                    </div>
                  </div>

                  <!-- 비밀번호 -->
                  <div class="space-y-1.5">
                    <label for="register-password" class="block text-sm font-medium text-slate-700 dark:text-slate-300">
                      비밀번호
                    </label>
                    <div class="glass-input rounded-lg flex items-center px-3">
                      <span class="material-symbols-outlined text-slate-400 text-xl mr-2">lock</span>
                      <input
                        id="register-password"
                        v-model="registerPassword"
                        :type="showRegisterPassword ? 'text' : 'password'"
                        placeholder="대/소문자, 숫자, 특수문자 포함 (8자 이상)"
                        autocomplete="new-password"
                        required
                        minlength="8"
                        class="w-full py-2.5 bg-transparent outline-none text-slate-900 dark:text-white placeholder-slate-400"
                      />
                      <button
                        type="button"
                        class="text-slate-400 hover:text-slate-600 dark:hover:text-slate-300 transition-colors"
                        tabindex="-1"
                        @click="showRegisterPassword = !showRegisterPassword"
                      >
                        <span class="material-symbols-outlined text-xl">
                          {{ showRegisterPassword ? 'visibility_off' : 'visibility' }}
                        </span>
                      </button>
                    </div>
                  </div>

                  <!-- 비밀번호 확인 -->
                  <div class="space-y-1.5">
                    <label for="register-password-confirm" class="block text-sm font-medium text-slate-700 dark:text-slate-300">
                      비밀번호 확인
                    </label>
                    <div class="glass-input rounded-lg flex items-center px-3">
                      <span class="material-symbols-outlined text-slate-400 text-xl mr-2">lock</span>
                      <input
                        id="register-password-confirm"
                        v-model="registerPasswordConfirm"
                        :type="showRegisterPassword ? 'text' : 'password'"
                        placeholder="비밀번호를 다시 입력해 주세요"
                        autocomplete="new-password"
                        required
                        minlength="8"
                        class="w-full py-2.5 bg-transparent outline-none text-slate-900 dark:text-white placeholder-slate-400"
                      />
                    </div>
                  </div>

                  <!-- 가입 버튼 -->
                  <button
                    type="submit"
                    :disabled="authStore.isLoading"
                    class="w-full py-2.5 rounded-lg bg-slate-900 dark:bg-white text-white dark:text-slate-900 font-semibold text-sm hover:bg-slate-800 dark:hover:bg-slate-100 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
                  >
                    <span v-if="authStore.isLoading" class="flex items-center justify-center gap-2">
                      <span class="material-symbols-outlined animate-spin text-lg">progress_activity</span>
                      가입 중...
                    </span>
                    <span v-else>회원가입</span>
                  </button>
                </form>
              </div>
            </div>
          </div>
        </Transition>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
/* 오버레이 애니메이션 */
.modal-overlay-enter-active,
.modal-overlay-leave-active {
  transition: opacity 0.2s ease;
}
.modal-overlay-enter-from,
.modal-overlay-leave-to {
  opacity: 0;
}

/* 모달 콘텐츠 애니메이션 */
.modal-content-enter-active {
  transition: all 0.25s ease-out;
}
.modal-content-leave-active {
  transition: all 0.2s ease-in;
}
.modal-content-enter-from {
  opacity: 0;
  transform: scale(0.95) translateY(10px);
}
.modal-content-leave-to {
  opacity: 0;
  transform: scale(0.95) translateY(10px);
}
</style>
