<script setup lang="ts">
import { ref, onMounted, onUnmounted, watch, nextTick } from "vue";

interface Props {
    modelValue: boolean;
}

interface Emits {
    (e: "update:modelValue", value: boolean): void;
    (e: "search", query: string): void;
}

const props = defineProps<Props>();
const emit = defineEmits<Emits>();

const searchQuery = ref("");
const searchInputRef = ref<HTMLInputElement | null>(null);

// Close modal on Escape key
function handleKeydown(event: KeyboardEvent): void {
    if (event.key === "Escape" && props.modelValue) {
        closeModal();
    }
}

function closeModal(): void {
    emit("update:modelValue", false);
    searchQuery.value = "";
}

function handleBackdropClick(event: MouseEvent): void {
    console.log(event.target);
    console.log(event.currentTarget);
    if (event.target === event.currentTarget) {
        closeModal();
    }
}

function handleSubmit(): void {
    const normalized = searchQuery.value.trim();
    if (normalized) {
        emit("search", normalized);
        closeModal();
    }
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

onMounted(() => {
    document.addEventListener("keydown", handleKeydown);
});

onUnmounted(() => {
    document.removeEventListener("keydown", handleKeydown);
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
                        class="relative w-full max-w-2xl bg-white/90 dark:bg-slate-800/90 backdrop-blur-xl rounded-2xl shadow-2xl overflow-hidden">
                        <!-- Search Input -->
                        <div class="px-6 py-5">
                            <div
                                class="glass-input flex items-center gap-4 px-4 py-3 rounded-xl focus-within:ring-2 focus-within:ring-primary/30 transition-shadow">
                                <span class="material-symbols-outlined text-slate-400 dark:text-slate-500 text-2xl">
                                    search
                                </span>
                                <input ref="searchInputRef" v-model="searchQuery" type="text" placeholder="뉴스 검색..."
                                    class="flex-1 bg-transparent text-lg text-slate-900 dark:text-slate-100 placeholder-slate-400 dark:placeholder-slate-500 outline-none border-none"
                                    @keydown.enter="handleSubmit" />
                                <button v-if="searchQuery" @click="searchQuery = ''"
                                    class="p-1 hover:bg-slate-200/50 dark:hover:bg-slate-700/50 rounded-lg transition-colors">
                                    <span class="material-symbols-outlined text-slate-400 dark:text-slate-500 text-xl">
                                        close
                                    </span>
                                </button>
                            </div>
                        </div>

                        <!-- Search Suggestions/Results Area -->
                        <div class="px-4 py-3 max-h-[60vh] overflow-y-auto">
                            <div v-if="!searchQuery" class="text-center py-8 text-slate-400 dark:text-slate-500">
                                <span class="material-symbols-outlined text-5xl mb-2 opacity-50">
                                    public
                                </span>
                                <p class="text-sm">뉴스를 검색해보세요</p>
                            </div>

                            <!-- You can add search suggestions or recent searches here -->
                        </div>

                        <!-- Footer with keyboard shortcuts -->
                        <div
                            class="px-6 py-3 bg-slate-50/50 dark:bg-slate-900/50 border-t border-slate-200/50 dark:border-slate-700/50 flex items-center justify-between text-xs text-slate-500 dark:text-slate-400">
                            <div class="flex items-center gap-4">
                                <div class="flex items-center gap-1">
                                    <kbd
                                        class="px-2 py-1 bg-white dark:bg-slate-800 border border-slate-300 dark:border-slate-600 rounded shadow-sm">
                                        Enter
                                    </kbd>
                                    <span>검색</span>
                                </div>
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
