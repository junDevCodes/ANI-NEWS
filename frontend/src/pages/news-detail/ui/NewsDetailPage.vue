<script setup lang="ts">
import { useAuthStore } from "@/entities/auth/model/authStore";
import { logInfo } from "@/shared/lib/logger";
import { Icon, TheHeader, TheSideNav } from "@/shared/ui";
import { onMounted, onUnmounted, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useNewsDetailStore } from "@/features/news-detail";
import AiSummaryCard from "./AiSummaryCard.vue";

const route = useRoute();
const router = useRouter();
const store = useNewsDetailStore();
const authStore = useAuthStore();

// ============================================
// Lifecycle
// ============================================

/** visibilitychange 핸들러: 탭 전환 시 읽기 타이머 일시정지/재개 */
function handleVisibilityChange(): void {
    if (document.hidden) {
        store.pauseReadingTimer();
    } else {
        store.startReadingTimer();
    }
}

onMounted(() => {
    const articleId = Number(route.params.id);
    if (!isNaN(articleId)) {
        void store.loadArticle(articleId);
    }
    // 읽기 타이머 시작
    store.startReadingTimer();
    document.addEventListener("visibilitychange", handleVisibilityChange);
});

onUnmounted(async () => {
    document.removeEventListener("visibilitychange", handleVisibilityChange);
    // 읽기 시간 보고 완료 후 스토어 초기화 (순서 보장)
    const articleId = Number(route.params.id);
    if (!isNaN(articleId)) {
        await store.sendReadingTime(articleId);
    }
    store.reset();
});

watch(() => route.params.id, (newId, oldId) => {
    // 이전 기사 읽기 시간 보고 (기사 간 이동 시)
    const oldArticleId = Number(oldId);
    if (!isNaN(oldArticleId)) {
        void store.sendReadingTime(oldArticleId);
    }
    // 타이머 초기화 후 새 기사 로드
    store.pauseReadingTimer();
    const articleId = Number(newId);
    if (!isNaN(articleId)) {
        void store.loadArticle(articleId);
        store.startReadingTimer();
    }
});

// ============================================
// Event Handlers
// ============================================

function handleBackClick(): void {
    router.back();
}

function handleLikeClick(): void {
    if (!authStore.isAuthenticated) {
        authStore.openLoginModal();
        return;
    }
    void store.toggleLike();
}

function handleKeywordClick(keywordId: number): void {
    logInfo("키워드 클릭", { keywordId });
}

function handleRelatedArticleClick(articleId: number): void {
    router.push(`/news/${articleId}`);
}

// ============================================
// Helpers
// ============================================

function formatDate(dateString: string): string {
    const date = new Date(dateString);
    const now = new Date();
    const diffMs = now.getTime() - date.getTime();
    const diffMinutes = Math.floor(diffMs / (1000 * 60));
    const diffHours = Math.floor(diffMs / (1000 * 60 * 60));
    const diffDays = Math.floor(diffHours / 24);

    if (diffMinutes < 60) {
        return `${diffMinutes}분 전`;
    } else if (diffHours < 24) {
        return `${diffHours}시간 전`;
    } else if (diffDays < 7) {
        return `${diffDays}일 전`;
    } else {
        return date.toLocaleDateString("ko-KR", {
            year: "numeric",
            month: "long",
            day: "numeric",
        });
    }
}
</script>

<template>
    <div
        class="mesh-bg font-sans h-screen overflow-y-hidden text-slate-900 dark:text-slate-100 flex flex-col transition-colors duration-150">
        <TheHeader />

        <main class="flex-1 overflow-y-auto">
            <!-- 로딩 상태 -->
            <div v-if="store.isLoading"
                class="max-w-[900px] mx-auto px-6 lg:px-10 py-8 flex items-center justify-center min-h-[60vh]">
                <div class="flex flex-col items-center gap-4">
                    <div class="w-8 h-8 border-2 border-primary border-t-transparent rounded-full animate-spin" />
                    <p class="text-sm text-slate-500">기사를 불러오는 중입니다.</p>
                </div>
            </div>

            <!-- 에러 상태 -->
            <div v-else-if="store.error" class="max-w-[900px] mx-auto px-6 lg:px-10 py-8">
                <div class="glass-panel p-8 rounded-2xl text-center">
                    <Icon name="error" class="text-5xl text-red-500 mb-4" />
                    <h2 class="text-xl font-bold mb-2">기사를 불러올 수 없습니다</h2>
                    <p class="text-slate-500 mb-6">{{ store.error }}</p>
                    <button @click="handleBackClick"
                        class="px-6 py-2 bg-primary text-white rounded-lg hover:bg-primary/90 transition-colors">
                        뒤로 가기
                    </button>
                </div>
            </div>

            <!-- 데이터 표시 -->
            <div v-else-if="store.attrs && store.rels" class="max-w-[900px] mx-auto px-6 lg:px-10 py-8">
                <!-- 뒤로 가기 버튼 -->
                <button @click="handleBackClick"
                    class="flex items-center gap-2 mb-6 text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white transition-colors group">
                    <Icon name="arrow_back" class="text-xl group-hover:-translate-x-1 transition-transform" />
                    <span class="text-sm font-medium">뒤로 가기</span>
                </button>

                <!-- 카테고리 배지 -->
                <div class="mb-4">
                    <span
                        class="inline-flex items-center px-3 py-1 rounded-full text-xs font-semibold bg-primary/10 text-primary">
                        {{ store.rels.category.name }}
                    </span>
                </div>

                <!-- 제목 -->
                <h1 class="text-4xl font-bold tracking-tight text-slate-900 dark:text-white leading-tight mb-6">
                    {{ store.attrs.title }}
                </h1>

                <!-- 메타 정보 -->
                <div
                    class="flex items-center justify-between mb-8 pb-6 border-b border-slate-200/50 dark:border-white/5">
                    <div class="flex items-center gap-4">
                        <!-- 출처 정보 -->
                        <div class="flex items-center gap-2">
                            <div v-if="store.rels.source.logo_url"
                                class="w-8 h-8 rounded-full bg-slate-100 dark:bg-slate-800 flex items-center justify-center overflow-hidden">
                                <img :src="store.rels.source.logo_url" :alt="store.rels.source.name"
                                    class="w-full h-full object-cover" referrerpolicy="no-referrer" />
                            </div>
                            <div v-else
                                class="w-8 h-8 rounded-full bg-slate-100 dark:bg-slate-800 flex items-center justify-center">
                                <Icon name="article" class="text-slate-400 text-sm" />
                            </div>
                            <div class="flex flex-col">
                                <span class="text-sm font-semibold text-slate-900 dark:text-white">{{
                                    store.rels.source.name }}</span>
                                <span class="text-xs text-slate-500">{{
                                    store.attrs.writer
                                    }}</span>
                            </div>
                        </div>

                        <!-- 구분선 -->
                        <div class="w-px h-8 bg-slate-200 dark:bg-slate-700"></div>

                        <!-- 날짜 및 조회수 -->
                        <div class="flex items-center gap-4 text-xs text-slate-500">
                            <div class="flex items-center gap-1">
                                <Icon name="schedule" class="text-xs" />
                                <span>{{ formatDate(store.attrs.write_date) }}</span>
                            </div>
                            <div class="flex items-center gap-1">
                                <Icon name="visibility" class="text-xs" />
                                <span>{{ store.attrs.view_count.toLocaleString() }}</span>
                            </div>
                        </div>
                    </div>

                    <!-- 액션 버튼 -->
                    <div class="flex items-center gap-3">
                        <button @click="handleLikeClick"
                            class="flex items-center gap-1 px-3 py-1.5 rounded-full transition-colors" :class="store.attrs.is_liked
                                ? 'bg-red-50 dark:bg-red-900/20 text-red-500'
                                : 'bg-slate-100 dark:bg-slate-800 text-slate-400 hover:text-red-500'
                                ">
                            <Icon name="favorite" class="text-lg" :filled="store.attrs.is_liked" />
                            <span class="text-sm font-medium">
                                {{ store.attrs.like_count }}
                            </span>
                        </button>
                        <button
                            class="p-2 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-400 hover:text-slate-900 dark:hover:text-white transition-colors">
                            <Icon name="share" class="text-lg" />
                        </button>
                        <button
                            class="p-2 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-400 hover:text-slate-900 dark:hover:text-white transition-colors">
                            <Icon name="more_horiz" class="text-lg" />
                        </button>
                    </div>
                </div>

                <!-- AI 요약 카드 -->
                <AiSummaryCard
                    :structured="store.aiSummaryStructured"
                    :legacy-text="store.aiSummaryLegacy"
                    :is-loading="store.isSummarizing"
                    :has-error="store.summarizeError"
                    :image-url="store.attrs?.image_url ?? null"
                    :title="store.attrs?.title ?? ''"
                    class="mb-8"
                />

                <!-- 키워드 -->
                <div v-if="store.rels.keywords.length > 0" class="mb-8">
                    <h3 class="text-sm font-semibold text-slate-500 dark:text-slate-400 mb-3">
                        관련 키워드
                    </h3>
                    <div class="flex flex-wrap gap-2">
                        <button v-for="keyword in store.rels.keywords" :key="keyword.id"
                            @click="handleKeywordClick(keyword.id)"
                            class="px-4 py-2 rounded-full bg-slate-100 dark:bg-slate-800 text-sm font-medium text-slate-700 dark:text-slate-300 hover:bg-primary/10 hover:text-primary transition-colors">
                            #{{ keyword.name }}
                        </button>
                    </div>
                </div>

                <!-- 원문 보기 -->
                <div
                    class="mb-10 p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-900/50">
                    <a :href="store.attrs.original_url" target="_blank"
                        class="flex items-center gap-2 text-sm font-medium text-primary hover:underline">
                        <Icon name="open_in_new" class="text-lg" />
                        <span>원문 기사 보기 ({{ store.rels.source.domain }})</span>
                    </a>
                </div>

                <!-- 관련 기사 -->
                <div v-if="store.rels.related_articles.length > 0"
                    class="pt-8 border-t border-slate-200/50 dark:border-white/5">
                    <h2 class="text-2xl font-bold text-slate-900 dark:text-white mb-6">
                        관련 기사
                    </h2>
                    <div class="space-y-4">
                        <article v-for="relatedArticle in store.rels.related_articles" :key="relatedArticle.id"
                            @click="handleRelatedArticleClick(relatedArticle.id)"
                            class="group cursor-pointer p-4 rounded-xl hover:bg-slate-50 dark:hover:bg-slate-900 transition-colors">
                            <h3
                                class="text-lg font-semibold text-slate-900 dark:text-white group-hover:text-primary transition-colors mb-2">
                                {{ relatedArticle.title }}
                            </h3>
                            <div class="flex items-center gap-2 text-xs text-slate-400">
                                <Icon name="schedule" class="text-xs" />
                                <span>{{ formatDate(relatedArticle.write_date) }}</span>
                            </div>
                        </article>
                    </div>
                </div>
            </div>
        </main>

        <TheSideNav />
    </div>
</template>
