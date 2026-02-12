<script setup lang="ts">
import { ref, onMounted, onUnmounted, watch, nextTick } from "vue";
import { useRouter } from "vue-router";
import { searchArticles } from "@/entities/article/api/articleApi";
import type { ArticleSummary } from "@/entities/article/model/types";

interface Props {
    modelValue: boolean;
}

interface Emits {
    (e: "update:modelValue", value: boolean): void;
    (e: "search", query: string): void;
}

const props = defineProps<Props>();
const emit = defineEmits<Emits>();
const router = useRouter();

const searchQuery = ref("");
const searchInputRef = ref<HTMLInputElement | null>(null);
const searchResults = ref<ArticleSummary[]>([]);
const isLoading = ref(false);
const isError = ref(false);

// Close modal on Escape key
function handleKeydown(event: KeyboardEvent): void {
    if (event.key === "Escape" && props.modelValue) {
        closeModal();
    }
}

function closeModal(): void {
    emit("update:modelValue", false);
    // Optional: clear search query on close
    // searchQuery.value = "";
    // searchResults.value = [];
}

function handleBackdropClick(event: MouseEvent): void {
    if (event.target === event.currentTarget) {
        closeModal();
    }
}

async function handleSubmit(): Promise<void> {
    const normalized = searchQuery.value.trim();
    if (normalized) {
        isLoading.value = true;
        isError.value = false;
        try {
            const response = await searchArticles({ q: normalized });
            // Handle response structure flexibility
            if (Array.isArray(response)) {
                searchResults.value = response;
            } else if (response && Array.isArray((response as any).data)) {
                 searchResults.value = (response as any).data;
            } else {
                console.warn("Unexpected response format", response);
                searchResults.value = [];
            }
        } catch (e) {
            console.error("Search failed", e);
            isError.value = true;
        } finally {
            isLoading.value = false;
        }
    }
}

function handleArticleClick(articleId: number): void {
    router.push(`/articles/${articleId}`);
    closeModal();
}

// Focus input when modal opens
watch(
    () => props.modelValue,
    async (isOpen) => {
        if (isOpen) {
            await nextTick();
            searchInputRef.value?.focus();
        }
    }
);

// Debounce Search
let debounceTimeout: ReturnType<typeof setTimeout> | null = null;
watch(searchQuery, (newQuery) => {
    if (debounceTimeout) {
        clearTimeout(debounceTimeout);
    }

    if (!newQuery.trim()) {
        searchResults.value = [];
        isLoading.value = false;
        return;
    }

    debounceTimeout = setTimeout(() => {
        handleSubmit();
    }, 500); // 500ms debounce
});

onMounted(() => {
    document.addEventListener("keydown", handleKeydown);
});

onUnmounted(() => {
    document.removeEventListener("keydown", handleKeydown);
    if (debounceTimeout) {
        clearTimeout(debounceTimeout);
    }
});
</script>

<template>
    <Teleport to="body">
        <Transition enter-active-class="transition-opacity duration-200 ease-out"
            leave-active-class="transition-opacity duration-150 ease-in" enter-from-class="opacity-0"
            enter-to-class="opacity-100" leave-from-class="opacity-100" leave-to-class="opacity-0">
            <div v-if="modelValue" class="fixed inset-0 z-50 flex items-start justify-center pt-[15vh] px-4">
                <!-- Backdrop -->
                <div class="absolute inset-0 bg-black/40 backdrop-blur-sm" @click="handleBackdropClick"></div>

                <!-- Modal Content -->
                <Transition enter-active-class="transition-all duration-200 ease-out"
                    leave-active-class="transition-all duration-150 ease-in"
                    enter-from-class="opacity-0 scale-95 -translate-y-4"
                    enter-to-class="opacity-100 scale-100 translate-y-0"
                    leave-from-class="opacity-100 scale-100 translate-y-0"
                    leave-to-class="opacity-0 scale-95 -translate-y-4">
                    <div v-if="modelValue"
                        class="relative w-full max-w-2xl bg-white/90 dark:bg-slate-800/90 backdrop-blur-xl rounded-2xl shadow-2xl overflow-hidden flex flex-col max-h-[70vh]">
                        <!-- Search Input -->
                        <div class="px-6 py-5 flex-shrink-0">
                            <div
                                class="glass-input flex items-center gap-4 px-4 py-3 rounded-xl focus-within:ring-2 focus-within:ring-primary/30 transition-shadow">
                                <span class="material-symbols-outlined text-slate-400 dark:text-slate-500 text-2xl">
                                    search
                                </span>
                                <input ref="searchInputRef" :value="searchQuery" 
                                    @input="searchQuery = ($event.target as HTMLInputElement).value" 
                                    type="text" placeholder="뉴스 검색..."
                                    class="flex-1 bg-transparent text-lg text-slate-900 dark:text-slate-100 placeholder-slate-400 dark:placeholder-slate-500 outline-none border-none" />
                                <button v-if="searchQuery" @click="searchQuery = ''"
                                    class="p-1 hover:bg-slate-200/50 dark:hover:bg-slate-700/50 rounded-lg transition-colors">
                                    <span class="material-symbols-outlined text-slate-400 dark:text-slate-500 text-xl">
                                        close
                                    </span>
                                </button>
                            </div>
                        </div>

                        <!-- Search Suggestions/Results Area -->
                        <div class="px-4 py-3 overflow-y-auto flex-1">
                            <!-- Loading State -->
                            <div v-if="isLoading" class="flex justify-center py-12">
                                <div class="animate-spin rounded-full h-8 w-8 border-b-2 border-primary"></div>
                            </div>

                            <!-- Error State -->
                            <div v-else-if="isError" class="text-center py-12 text-red-500">
                                <p class="mb-2">두 글자 이상 입력해주세요.</p>
                            </div>

                            <!-- Empty State (No Query) -->
                            <div v-else-if="!searchQuery && searchResults.length === 0" class="text-center py-12 text-slate-400 dark:text-slate-500">
                                <span class="material-symbols-outlined text-5xl mb-2 opacity-50">
                                    public
                                </span>
                                <p class="text-sm">관심있는 주제를 검색해보세요</p>
                            </div>

                            <!-- Empty Results -->
                            <div v-else-if="searchResults.length === 0 && searchQuery" class="text-center py-12 text-slate-400">
                                <p>검색 결과가 없습니다.</p>
                            </div>

                            <!-- Results List -->
                            <div v-else class="space-y-2 pb-4">
                                <div v-for="article in searchResults" :key="article.id" 
                                    @click="handleArticleClick(article.id)"
                                    class="flex gap-4 p-3 hover:bg-slate-200/50 dark:hover:bg-slate-700/50 rounded-md cursor-pointer transition-colors group">
                                    <!-- Image if available -->
                                    <div v-if="article.image_url" class="w-20 h-20 rounded-lg overflow-hidden flex-shrink-0 bg-slate-200 dark:bg-slate-700">
                                        <img :src="article.image_url" :alt="article.title" class="w-full h-full object-cover group-hover:scale-105 transition-transform duration-300" 
                                            loading="lazy" />
                                    </div>
                                    <div class="flex-1 min-w-0 flex flex-col justify-center">
                                        <!-- Title with highlight support -->
                                        <h3 class="font-medium text-slate-900 dark:text-slate-100 line-clamp-2 leading-snug mb-1" v-html="article.title_highlight || article.title"></h3>
                                        <!-- Content snippet (optional) -->
                                        <!-- <p class="text-sm text-slate-500 line-clamp-2" v-html="article.content_highlight || article.content"></p> -->
                                        
                                        <div class="flex items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
                                            <span v-if="article.writer" class="font-medium text-primary">{{ article.writer }}</span>
                                            <span v-if="article.writer">•</span>
                                            <span>{{ article.write_date?.substring(0, 10) }}</span>
                                        </div>
                                    </div>
                                </div>
                            </div>
                        </div>

                        <!-- Footer with keyboard shortcuts -->
                        <div
                            class="px-6 py-3 bg-slate-50/50 dark:bg-slate-900/50 border-t border-slate-200/50 dark:border-slate-700/50 flex items-center justify-between flex-shrink-0 text-xs text-slate-500 dark:text-slate-400">
                            <div class="flex items-center gap-4">
                                <div class="flex items-center gap-1">
                                    <kbd
                                        class="px-2 py-1 bg-white dark:bg-slate-800 border border-slate-300 dark:border-slate-600 rounded shadow-sm">
                                        Esc
                                    </kbd>
                                    <span>닫기</span>
                                </div>
                            </div>
                        </div>
                    </div>
                </Transition>
            </div>
        </Transition>
    </Teleport>
</template>
<style scoped>
/* Custom scrollbar for search results */
.overflow-y-auto::-webkit-scrollbar {
    width: 8px;
}

.overflow-y-auto::-webkit-scrollbar-track {
    background: transparent;
}

.overflow-y-auto::-webkit-scrollbar-thumb {
    background: rgba(148, 163, 184, 0.3);
    border-radius: 4px;
}

.overflow-y-auto::-webkit-scrollbar-thumb:hover {
    background: rgba(148, 163, 184, 0.5);
}

/* Smooth backdrop blur */
.backdrop-blur-sm {
    backdrop-filter: blur(8px);
}

.backdrop-blur-xl {
    backdrop-filter: blur(20px);
}
</style>
