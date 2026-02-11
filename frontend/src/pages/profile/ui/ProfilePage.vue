<script setup lang="ts">
import { ProfileCard } from "@/entities/user";
import { useProfileStore } from "@/features/profile";
import { logInfo } from "@/shared/lib/logger";
import { Icon, TheHeader, TheSideNav } from "@/shared/ui";
import { onMounted, onUnmounted, ref } from "vue";

const profileStore = useProfileStore();
const isEditing = ref(false);

// ============================================
// Lifecycle
// ============================================

onMounted(() => {
    void profileStore.loadProfile();
});

onUnmounted(() => {
    profileStore.reset();
});

// ============================================
// Event Handlers
// ============================================

function handleNotificationClick(): void {
    logInfo("프로필 페이지 알림 패널 요청");
}

function handleEditClick(): void {
    isEditing.value = true;
    logInfo("프로필 편집 모드 활성화");
}

async function handleSaveClick(nickname: string): Promise<void> {
    await profileStore.updateNickname(nickname);
    if (!profileStore.error) {
        isEditing.value = false;
        logInfo("닉네임 변경 완료", { nickname });
    }
}

function handleCancelClick(): void {
    isEditing.value = false;
    logInfo("프로필 편집 취소");
}
</script>

<template>
    <div
        class="mesh-bg font-sans h-screen overflow-y-hidden text-slate-900 dark:text-slate-100 flex flex-col transition-colors duration-150">
        <TheHeader @notification-click="handleNotificationClick" />

        <main class="flex-1 overflow-y-auto">
            <!-- 로딩 상태 -->
            <div v-if="profileStore.isLoading && !profileStore.profile"
                class="max-w-[900px] mx-auto px-6 lg:px-10 py-8 flex items-center justify-center min-h-[60vh]">
                <div class="flex flex-col items-center gap-4">
                    <div class="w-8 h-8 border-2 border-primary border-t-transparent rounded-full animate-spin" />
                    <p class="text-sm text-slate-500">프로필을 불러오는 중입니다.</p>
                </div>
            </div>

            <!-- 에러 상태 -->
            <div v-else-if="profileStore.error && !profileStore.profile"
                class="max-w-[900px] mx-auto px-6 lg:px-10 py-8">
                <div class="glass-panel p-8 rounded-2xl text-center">
                    <Icon name="error" class="text-5xl text-red-500 mb-4" />
                    <h2 class="text-xl font-bold mb-2">프로필을 불러올 수 없습니다</h2>
                    <p class="text-slate-500 mb-6">{{ profileStore.error }}</p>
                    <button @click="profileStore.loadProfile()"
                        class="px-6 py-2 bg-primary text-white rounded-lg hover:bg-primary/90 transition-colors">
                        다시 시도
                    </button>
                </div>
            </div>

            <!-- 프로필 표시 -->
            <div v-else-if="profileStore.profile" class="max-w-[900px] mx-auto px-6 lg:px-10 py-8">
                <div class="mb-6">
                    <h1 class="text-3xl font-bold text-slate-900 dark:text-white">프로필</h1>
                    <p class="text-slate-500 mt-2">내 정보를 확인하고 관리할 수 있습니다.</p>
                </div>

                <ProfileCard :profile="profileStore.profile?.data" :is-editing="isEditing" @edit-click="handleEditClick"
                    @save-click="handleSaveClick" @cancel-click="handleCancelClick" />

                <!-- 에러 메시지 (닉네임 변경 실패 시) -->
                <div v-if="profileStore.error"
                    class="mt-4 p-4 rounded-lg bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800">
                    <div class="flex items-center gap-2 text-red-600 dark:text-red-400">
                        <Icon name="error" class="text-lg" />
                        <span class="text-sm font-medium">{{ profileStore.error }}</span>
                    </div>
                </div>
            </div>
        </main>

        <TheSideNav active-id="profile" />
    </div>
</template>
