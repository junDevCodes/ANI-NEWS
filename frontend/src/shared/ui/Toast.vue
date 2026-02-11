<script setup lang="ts">
import { useToastStore } from "@/shared/model/toast.store";

const { toasts, removeToast } = useToastStore();
</script>

<template>
  <TransitionGroup
    tag="div"
    name="toast-fade"
    class="fixed bottom-6 right-6 z-50 flex flex-col gap-3 items-end"
  >
    <div
      v-for="toast in toasts"
      :key="toast.id"
      class="flex items-start w-96 p-4 bg-white rounded-xl shadow-lg border-l-4 overflow-hidden"
      :class="{
        'border-red-500': toast.type === 'error',
        'border-yellow-400': toast.type === 'warning',
        'border-blue-500': toast.type === 'info',
        'border-green-500': toast.type === 'success',
      }"
    >
      <div class="flex-shrink-0 mr-3 mt-0.5">
        <div
          :class="{
            'text-red-500': toast.type === 'error',
            'text-yellow-400': toast.type === 'warning',
            'text-blue-500': toast.type === 'info',
            'text-green-500': toast.type === 'success',
          }"
        >
          <svg class="w-5 h-5" fill="currentColor" viewBox="0 0 20 20">
            <path
              fill-rule="evenodd"
              d="M18 10a8 8 0 11-16 0 8 8 0 0116 0zm-7-4a1 1 0 11-2 0 1 1 0 012 0zM9 9a1 1 0 000 2v3a1 1 0 001 1h1a1 1 0 100-2v-3a1 1 0 00-1-1H9z"
              clip-rule="evenodd"
            ></path>
          </svg>
        </div>
      </div>
      <div class="flex-1 min-w-0">
        <h3 class="text-sm font-bold text-gray-900 leading-tight">
          {{ toast.title }}
        </h3>
        <p class="mt-1 text-sm text-gray-500 leading-snug">
          {{ toast.message }}
        </p>
        <div class="mt-3 flex gap-3 text-xs font-semibold">
          <button
            v-if="toast.type === 'error'"
            @click="toast.onRetry"
            class="text-red-500 hover:text-red-600 transition-colors"
          >
            Retry
          </button>
          <button
            @click="removeToast(toast.id)"
            class="text-gray-400 hover:text-gray-600 transition-colors"
          >
            Dismiss
          </button>
        </div>
      </div>
      <button
        @click="removeToast(toast.id)"
        class="ml-4 flex-shrink-0 text-gray-300 hover:text-gray-500"
      >
        <svg
          class="w-4 h-4"
          fill="none"
          stroke="currentColor"
          viewBox="0 0 24 24"
        >
          <path
            stroke-linecap="round"
            stroke-linejoin="round"
            stroke-width="2"
            d="M6 18L18 6M6 6l12 12"
          />
        </svg>
      </button>
    </div>
  </TransitionGroup>
</template>

<style scoped>
.toast-fade-enter-active,
.toast-fade-leave-active {
  transition: all 0.4s cubic-bezier(0.175, 0.885, 0.32, 1.275);
}

.toast-fade-enter-from {
  opacity: 0;
  transform: translateX(30px);
}

.toast-fade-leave-to {
  opacity: 0;
  transform: scale(0.9);
}
</style>
