<script setup lang="ts">
/**
 * ProfileCard 컴포넌트
 * 사용자 프로필 정보를 표시하고 닉네임 편집 기능 제공
 */
import { computed, ref } from 'vue';
import type { ProfileResponse } from '@/features/profile';
import { Icon } from '@/shared/ui';
import Avatar from '@/shared/ui/Avatar.vue';

// ============================================
// Props & Emits
// ============================================

interface Props {
    profile: ProfileResponse["data"];
    isEditing: boolean;
}

interface Emits {
    (e: 'edit-click'): void;
    (e: 'save-click', nickname: string): void;
    (e: 'cancel-click'): void;
}

const props = defineProps<Props>();
const emit = defineEmits<Emits>();

// ============================================
// State
// ============================================

const editedNickname = ref('');

// ============================================
// Computed
// ============================================

const roleLabel = computed(() => {
    return props.profile.role === 'admin' ? '관리자' : '일반 사용자';
});

const formattedDate = computed(() => {
    const date = new Date(props.profile.date_joined);
    return date.toLocaleDateString('ko-KR', {
        year: 'numeric',
        month: 'long',
        day: 'numeric',
    });
});

// ============================================
// Methods
// ============================================

function handleEditClick(): void {
    editedNickname.value = props.profile.nickname;
    emit('edit-click');
}

function handleSaveClick(): void {
    emit('save-click', editedNickname.value);
}

function handleCancelClick(): void {
    editedNickname.value = '';
    emit('cancel-click');
}
</script>

<template>
    <div class="glass-panel rounded-2xl p-8 shadow-sm">
        <!-- 프로필 헤더 -->
        <div class="flex items-center gap-4 mb-8">
            <Avatar :alt="profile.nickname" :fallback="profile.nickname" size="lg" />
            <div>
                <h2 class="text-2xl font-bold text-slate-900 dark:text-white mb-1">
                    {{ profile.nickname }}
                </h2>
                <p class="text-sm text-slate-500">{{ profile.email }}</p>
            </div>
        </div>

        <!-- 프로필 정보 -->
        <div class="space-y-6">
            <!-- 닉네임 -->
            <div class="pb-6 border-b border-slate-200 dark:border-slate-800">
                <label class="block text-sm font-semibold text-slate-500 dark:text-slate-400 mb-2">
                    닉네임
                </label>
                <div v-if="!isEditing" class="flex items-center justify-between py-1.5">
                    <div class="text-base text-slate-900 dark:text-white">
                        {{ profile.nickname }}
                    </div>
                    <button @click="handleEditClick"
                        class="flex items-center gap-1 px-3 py-1 rounded-lg text-sm font-medium text-primary hover:bg-primary/10 transition-colors">
                        <Icon name="edit" class="text-base" />
                        <span>편집</span>
                    </button>
                </div>
                <div v-else class="flex items-center gap-3">
                    <input v-model="editedNickname" type="text"
                        class="flex-1 glass-input rounded-lg px-4 text-base text-slate-900 dark:text-white focus:ring-2 focus:ring-primary/30 transition-shadow"
                        placeholder="닉네임을 입력하세요" />
                    <button @click="handleSaveClick"
                        class="px-4 py-2 rounded-lg bg-primary text-white hover:bg-primary/90 transition-colors">
                        <Icon name="check" class="text-lg" />
                    </button>
                    <button @click="handleCancelClick"
                        class="px-4 py-2 rounded-lg bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 hover:bg-slate-200 dark:hover:bg-slate-700 transition-colors">
                        <Icon name="close" class="text-lg" />
                    </button>
                </div>
            </div>

            <!-- 이메일 -->
            <div class="pb-6 border-b border-slate-200 dark:border-slate-800">
                <label class="block text-sm font-semibold text-slate-500 dark:text-slate-400 mb-2">
                    이메일
                </label>
                <div class="text-base text-slate-900 dark:text-white py-1.5">{{ profile.email }}</div>
            </div>

            <!-- 역할 -->
            <!-- <div class="pb-6 border-b border-slate-200 dark:border-slate-800">
                <label class="block text-sm font-semibold text-slate-500 dark:text-slate-400 mb-2">
                    역할
                </label>
                <div class="flex items-center gap-2">
                    <span class="inline-flex items-center px-3 py-1 rounded-full text-xs font-semibold" :class="profile.role === 'admin'
                            ? 'bg-purple-100 dark:bg-purple-900/30 text-purple-600 dark:text-purple-400'
                            : 'bg-blue-100 dark:bg-blue-900/30 text-blue-600 dark:text-blue-400'
                        ">
                        {{ roleLabel }}
                    </span>
                </div>
            </div> -->

            <!-- 가입일 -->
            <div>
                <label class="block text-sm font-semibold text-slate-500 dark:text-slate-400 mb-2">
                    가입일
                </label>
                <div class="flex items-center gap-2 text-base text-slate-900 dark:text-white py-1.5">
                    <Icon name="calendar_today" class="text-lg text-slate-400" />
                    <span>{{ formattedDate }}</span>
                </div>
            </div>
        </div>
    </div>
</template>
