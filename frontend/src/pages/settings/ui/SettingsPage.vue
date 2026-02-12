<script setup lang="ts">
/**
 * SettingsPage 컴포넌트
 * 사용자 AI 설정 관리 페이지 — 맞춤 지시사항, 응답 언어 등
 */
import { useSettingsStore } from "@/features/settings";
import { useAuthStore } from "@/entities/auth/model/authStore";
import { logInfo } from "@/shared/lib/logger";
import { Icon, TheHeader, TheSideNav } from "@/shared/ui";
import { onMounted, onUnmounted, ref, watch } from "vue";
import { useRouter } from "vue-router";

const settingsStore = useSettingsStore();
const authStore = useAuthStore();
const router = useRouter();

// ============================================
// State
// ============================================

/** 맞춤 지시사항 편집 값 */
const editInstructions = ref("");
/** 응답 언어 편집 값 */
const editLanguage = ref<"ko" | "en" | "auto">("ko");
/** 편집 모드 여부 (맞춤 지시사항) */
const isEditingInstructions = ref(false);
/** 최대 글자 수 */
const MAX_CHARS = 1500;

// ============================================
// Lifecycle
// ============================================

onMounted(async () => {
  // 비로그인 시 로그인 모달 열기
  if (!authStore.isAuthenticated) {
    authStore.openLoginModal();
    router.push("/");
    return;
  }
  await settingsStore.loadSettings();
  syncFromStore();
});

onUnmounted(() => {
  settingsStore.clearMessages();
});

// ============================================
// 스토어 동기화
// ============================================

/** 스토어 값을 로컬 편집 상태에 동기화 */
function syncFromStore(): void {
  editInstructions.value = settingsStore.customInstructions;
  editLanguage.value = settingsStore.responseLanguage;
}

// 스토어 로드 완료 시 동기화
watch(
  () => settingsStore.isLoaded,
  (loaded) => {
    if (loaded) syncFromStore();
  },
);

// ============================================
// Event Handlers
// ============================================

function handleNotificationClick(): void {
  logInfo("설정 페이지 알림 패널 요청");
}

/** 맞춤 지시사항 편집 시작 */
function handleEditInstructions(): void {
  editInstructions.value = settingsStore.customInstructions;
  isEditingInstructions.value = true;
  settingsStore.clearMessages();
  logInfo("맞춤 지시사항 편집 모드 활성화");
}

/** 맞춤 지시사항 저장 */
async function handleSaveInstructions(): Promise<void> {
  const success = await settingsStore.saveSettings({
    custom_instructions: editInstructions.value.trim(),
  });
  if (success) {
    isEditingInstructions.value = false;
    logInfo("맞춤 지시사항 저장 완료");
  }
}

/** 맞춤 지시사항 편집 취소 */
function handleCancelInstructions(): void {
  editInstructions.value = settingsStore.customInstructions;
  isEditingInstructions.value = false;
  settingsStore.clearMessages();
  logInfo("맞춤 지시사항 편집 취소");
}

/** 맞춤 지시사항 초기화 */
async function handleResetInstructions(): Promise<void> {
  const success = await settingsStore.saveSettings({
    custom_instructions: "",
  });
  if (success) {
    editInstructions.value = "";
    isEditingInstructions.value = false;
    logInfo("맞춤 지시사항 초기화 완료");
  }
}

/** 응답 언어 변경 */
async function handleLanguageChange(lang: "ko" | "en" | "auto"): Promise<void> {
  editLanguage.value = lang;
  await settingsStore.saveSettings({ response_language: lang });
  logInfo("응답 언어 변경", { language: lang });
}
</script>

<template>
  <div
    class="mesh-bg font-sans h-screen overflow-y-hidden text-slate-900 dark:text-slate-100 flex flex-col transition-colors duration-150"
  >
    <TheHeader @notification-click="handleNotificationClick" />

    <main class="flex-1 overflow-y-auto">
      <!-- 로딩 상태 -->
      <div
        v-if="settingsStore.isLoading && !settingsStore.isLoaded"
        class="max-w-[900px] mx-auto px-6 lg:px-10 py-8 flex items-center justify-center min-h-[60vh]"
      >
        <div class="flex flex-col items-center gap-4">
          <div
            class="w-8 h-8 border-2 border-primary border-t-transparent rounded-full animate-spin"
          />
          <p class="text-sm text-slate-500">설정을 불러오는 중입니다.</p>
        </div>
      </div>

      <!-- 에러 상태 (로드 실패) -->
      <div
        v-else-if="settingsStore.error && !settingsStore.isLoaded"
        class="max-w-[900px] mx-auto px-6 lg:px-10 py-8"
      >
        <div class="glass-panel p-8 rounded-2xl text-center">
          <Icon name="error" class="text-5xl text-red-500 mb-4" />
          <h2 class="text-xl font-bold mb-2">설정을 불러올 수 없습니다</h2>
          <p class="text-slate-500 mb-6">{{ settingsStore.error }}</p>
          <button
            class="px-6 py-2 bg-primary text-white rounded-lg hover:bg-primary/90 transition-colors"
            @click="settingsStore.loadSettings()"
          >
            다시 시도
          </button>
        </div>
      </div>

      <!-- 설정 메인 -->
      <div v-else class="max-w-[900px] mx-auto px-6 lg:px-10 py-8">
        <!-- 페이지 헤더 -->
        <div class="mb-6">
          <h1 class="text-3xl font-bold text-slate-900 dark:text-white">설정</h1>
          <p class="text-slate-500 mt-2">
            AI 어시스턴트의 응답 방식을 맞춤 설정할 수 있습니다.
          </p>
        </div>

        <!-- 성공 메시지 -->
        <Transition
          enter-active-class="transition-all duration-300 ease-out"
          enter-from-class="opacity-0 -translate-y-2"
          enter-to-class="opacity-100 translate-y-0"
          leave-active-class="transition-all duration-200 ease-in"
          leave-from-class="opacity-100 translate-y-0"
          leave-to-class="opacity-0 -translate-y-2"
        >
          <div
            v-if="settingsStore.successMessage"
            class="mb-4 p-4 rounded-lg bg-emerald-50 dark:bg-emerald-900/20 border border-emerald-200 dark:border-emerald-800"
          >
            <div class="flex items-center gap-2 text-emerald-600 dark:text-emerald-400">
              <Icon name="check_circle" class="text-lg" />
              <span class="text-sm font-medium">{{ settingsStore.successMessage }}</span>
            </div>
          </div>
        </Transition>

        <!-- 에러 메시지 (저장 실패 시) -->
        <div
          v-if="settingsStore.error && settingsStore.isLoaded"
          class="mb-4 p-4 rounded-lg bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800"
        >
          <div class="flex items-center gap-2 text-red-600 dark:text-red-400">
            <Icon name="error" class="text-lg" />
            <span class="text-sm font-medium">{{ settingsStore.error }}</span>
          </div>
        </div>

        <!-- ==========================================
             섹션 1: 맞춤 지시사항
             ========================================== -->
        <div class="glass-panel rounded-2xl p-8 shadow-sm mb-6">
          <!-- 섹션 헤더 -->
          <div class="flex items-center gap-3 mb-2">
            <div
              class="w-10 h-10 rounded-xl bg-primary/10 flex items-center justify-center"
            >
              <Icon name="psychology" class="text-xl text-primary" />
            </div>
            <div>
              <h2 class="text-lg font-bold text-slate-900 dark:text-white">
                맞춤 지시사항
              </h2>
              <p class="text-sm text-slate-500">
                AI가 모든 대화에서 기억하고 따를 지시사항을 설정합니다.
              </p>
            </div>
          </div>

          <!-- 안내 문구 -->
          <div
            class="mb-6 p-4 rounded-lg bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-700"
          >
            <div class="flex items-start gap-3">
              <Icon
                name="lightbulb"
                class="text-lg text-amber-500 mt-0.5 flex-shrink-0"
              />
              <div class="text-sm text-slate-600 dark:text-slate-400 space-y-1">
                <p>예시: "나는 IT 업계에서 일하는 개발자야. 기술 뉴스에 관심이 많아."</p>
                <p>"답변은 간결하게 요약해줘. 불릿 포인트 형식을 선호해."</p>
                <p>"영어 기사도 한국어로 설명해줘."</p>
              </div>
            </div>
          </div>

          <!-- 지시사항 본문 -->
          <div class="space-y-4">
            <!-- 읽기 모드 -->
            <div v-if="!isEditingInstructions">
              <div
                v-if="settingsStore.customInstructions"
                class="p-4 rounded-lg bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-700 min-h-[80px]"
              >
                <p
                  class="text-sm text-slate-700 dark:text-slate-300 whitespace-pre-wrap leading-relaxed"
                >
                  {{ settingsStore.customInstructions }}
                </p>
              </div>
              <div
                v-else
                class="p-4 rounded-lg border-2 border-dashed border-slate-200 dark:border-slate-700 min-h-[80px] flex items-center justify-center"
              >
                <p class="text-sm text-slate-400">
                  아직 설정된 맞춤 지시사항이 없습니다.
                </p>
              </div>

              <!-- 편집 버튼 -->
              <div class="flex gap-2 mt-4">
                <button
                  class="flex items-center gap-1.5 px-4 py-2 rounded-lg text-sm font-medium text-primary hover:bg-primary/10 transition-colors"
                  @click="handleEditInstructions"
                >
                  <Icon name="edit" class="text-base" />
                  <span>{{ settingsStore.customInstructions ? "편집" : "작성하기" }}</span>
                </button>
                <button
                  v-if="settingsStore.customInstructions"
                  class="flex items-center gap-1.5 px-4 py-2 rounded-lg text-sm font-medium text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
                  @click="handleResetInstructions"
                >
                  <Icon name="restart_alt" class="text-base" />
                  <span>초기화</span>
                </button>
              </div>
            </div>

            <!-- 편집 모드 -->
            <div v-else>
              <div class="relative">
                <textarea
                  v-model="editInstructions"
                  class="w-full glass-input rounded-xl px-4 py-3 text-sm text-slate-900 dark:text-white resize-none focus:ring-2 focus:ring-primary/30 transition-shadow leading-relaxed"
                  rows="8"
                  :maxlength="MAX_CHARS"
                  placeholder="AI에게 전달할 맞춤 지시사항을 입력하세요.&#10;&#10;예: 나는 경제/금융 분야에 관심이 많은 투자자야.&#10;답변은 핵심만 간결하게 정리해줘.&#10;수치 데이터가 있으면 꼭 포함해줘."
                />
                <!-- 글자 수 카운터 -->
                <div
                  class="absolute bottom-3 right-3 text-xs"
                  :class="
                    editInstructions.length > MAX_CHARS * 0.9
                      ? 'text-amber-500'
                      : 'text-slate-400'
                  "
                >
                  {{ editInstructions.length }} / {{ MAX_CHARS }}
                </div>
              </div>

              <!-- 편집 액션 버튼 -->
              <div class="flex items-center gap-2 mt-4">
                <button
                  class="flex items-center gap-1.5 px-5 py-2 rounded-lg bg-primary text-white text-sm font-medium hover:bg-primary/90 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
                  :disabled="settingsStore.isSaving"
                  @click="handleSaveInstructions"
                >
                  <Icon
                    v-if="!settingsStore.isSaving"
                    name="save"
                    class="text-base"
                  />
                  <div
                    v-else
                    class="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin"
                  />
                  <span>{{ settingsStore.isSaving ? "저장 중..." : "저장" }}</span>
                </button>
                <button
                  class="flex items-center gap-1.5 px-4 py-2 rounded-lg text-sm font-medium text-slate-600 dark:text-slate-300 bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 dark:hover:bg-slate-700 transition-colors"
                  :disabled="settingsStore.isSaving"
                  @click="handleCancelInstructions"
                >
                  <Icon name="close" class="text-base" />
                  <span>취소</span>
                </button>
              </div>
            </div>
          </div>
        </div>

        <!-- ==========================================
             섹션 2: 응답 언어
             ========================================== -->
        <div class="glass-panel rounded-2xl p-8 shadow-sm mb-6">
          <div class="flex items-center gap-3 mb-6">
            <div
              class="w-10 h-10 rounded-xl bg-blue-500/10 flex items-center justify-center"
            >
              <Icon name="translate" class="text-xl text-blue-500" />
            </div>
            <div>
              <h2 class="text-lg font-bold text-slate-900 dark:text-white">
                응답 언어
              </h2>
              <p class="text-sm text-slate-500">
                AI 어시스턴트가 답변할 때 사용할 언어를 선택합니다.
              </p>
            </div>
          </div>

          <!-- 언어 옵션 -->
          <div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <button
              v-for="option in [
                { value: 'ko' as const, label: '한국어', icon: '🇰🇷', desc: '항상 한국어로 답변' },
                { value: 'en' as const, label: 'English', icon: '🇺🇸', desc: '항상 영어로 답변' },
                { value: 'auto' as const, label: '자동', icon: '🌐', desc: '질문 언어에 맞춰 답변' },
              ]"
              :key="option.value"
              class="flex items-center gap-3 p-4 rounded-xl border-2 transition-all duration-150"
              :class="
                editLanguage === option.value
                  ? 'border-primary bg-primary/5 dark:bg-primary/10'
                  : 'border-slate-200 dark:border-slate-700 hover:border-slate-300 dark:hover:border-slate-600'
              "
              @click="handleLanguageChange(option.value)"
            >
              <span class="text-2xl">{{ option.icon }}</span>
              <div class="text-left">
                <div
                  class="text-sm font-semibold"
                  :class="
                    editLanguage === option.value
                      ? 'text-primary'
                      : 'text-slate-900 dark:text-white'
                  "
                >
                  {{ option.label }}
                </div>
                <div class="text-xs text-slate-500">{{ option.desc }}</div>
              </div>
              <!-- 선택 체크 -->
              <Icon
                v-if="editLanguage === option.value"
                name="check_circle"
                class="ml-auto text-primary text-lg"
              />
            </button>
          </div>
        </div>

        <!-- ==========================================
             섹션 3: 추가 설정 안내
             ========================================== -->
        <div class="glass-panel rounded-2xl p-8 shadow-sm">
          <div class="flex items-center gap-3 mb-4">
            <div
              class="w-10 h-10 rounded-xl bg-slate-100 dark:bg-slate-800 flex items-center justify-center"
            >
              <Icon name="info" class="text-xl text-slate-400" />
            </div>
            <div>
              <h2 class="text-lg font-bold text-slate-900 dark:text-white">
                알아두세요
              </h2>
            </div>
          </div>

          <div class="space-y-3 text-sm text-slate-600 dark:text-slate-400">
            <div class="flex items-start gap-2">
              <Icon name="check" class="text-base text-emerald-500 mt-0.5 flex-shrink-0" />
              <p>맞춤 지시사항은 모든 새로운 대화에 자동으로 적용됩니다.</p>
            </div>
            <div class="flex items-start gap-2">
              <Icon name="check" class="text-base text-emerald-500 mt-0.5 flex-shrink-0" />
              <p>설정 변경은 다음 대화부터 반영됩니다. 진행 중인 대화에는 영향이 없습니다.</p>
            </div>
            <div class="flex items-start gap-2">
              <Icon name="check" class="text-base text-emerald-500 mt-0.5 flex-shrink-0" />
              <p>
                뉴스 검색 시 인용 규칙 등 시스템 지시사항은 맞춤 지시사항보다 우선합니다.
              </p>
            </div>
          </div>
        </div>
      </div>
    </main>

    <TheSideNav active-id="settings" />
  </div>
</template>
