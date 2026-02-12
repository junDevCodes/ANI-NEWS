<script setup lang="ts">
defineProps<{
  count: number;
}>();
</script>

<template>
  <div class="bg-white rounded-2xl p-6 shadow-sm border border-gray-100 hover:shadow-md transition-shadow">
    <div class="flex items-center justify-between mb-4">
      <h3 class="text-sm font-semibold text-gray-400 uppercase tracking-wider">Total Articles</h3>
      <div class="p-2 bg-blue-50 rounded-lg">
        <svg class="w-6 h-6 text-blue-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 20H5a2 2 0 01-2-2V6a2 2 0 012-2h10a2 2 0 012 2v1h2a2 2 0 012 2v2a2 2 0 01-2 2h-2v5l-3 3-3-3m0-8h.01"></path>
        </svg>
      </div>
    </div>
    <div class="flex items-baseline gap-2">
      <span class="text-4xl font-extrabold text-gray-900">
        {{ count.toLocaleString() }}
      </span>
      <span class="text-sm text-gray-500">건</span>
    </div>
    <div class="mt-4 text-xs text-gray-400">
      Collected today
    </div>
  </div>
</template>
