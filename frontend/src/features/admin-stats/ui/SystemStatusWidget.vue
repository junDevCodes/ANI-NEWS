<script setup lang="ts">
import type { AdminSystemStatus } from "@/entities/admin-stats/model/types";

defineProps<{
  status: AdminSystemStatus;
}>();

function formatNumber(value: number): string {
  if (value >= 10000) return `${(value / 10000).toFixed(1)}만`;
  if (value >= 1000) return `${(value / 1000).toFixed(1)}K`;
  return value.toLocaleString();
}
</script>

<template>
  <div class="bg-white rounded-2xl p-6 shadow-sm border border-gray-100">
    <h2 class="text-lg font-bold text-gray-800 mb-6 flex items-center gap-2">
      <span class="w-1 h-5 bg-red-500 rounded-full"></span>
      System Status
    </h2>

    <div class="grid grid-cols-2 md:grid-cols-4 gap-4">
      <!-- DB 상태 -->
      <div class="bg-gray-50 rounded-xl p-4 flex items-center gap-3">
        <div class="p-2 bg-blue-100 rounded-lg">
           <span class="material-symbols-outlined text-xl text-blue-600">database</span>
        </div>
        <div>
          <div class="text-xs text-gray-500 font-medium uppercase">Database</div>
          <div class="flex items-center gap-2 mt-1">
            <span
              :class="['w-2 h-2 rounded-full', status.database.status === 'up' ? 'bg-emerald-500' : 'bg-red-500']"
            ></span>
            <span class="text-sm font-bold text-gray-900">
              {{ status.database.status.toUpperCase() }}
            </span>
            <span v-if="status.database.latency_ms !== null" class="text-sm text-slate-400">
              {{ status.database.latency_ms }}ms
            </span>
          </div>
        </div>
      </div>

      <!-- ES 상태 -->
      <div class="bg-gray-50 rounded-xl p-4 flex items-center gap-3">
         <div class="p-2 bg-amber-100 rounded-lg">
           <span class="material-symbols-outlined text-xl text-amber-600">search</span>
        </div>
        <div>
          <div class="text-xs text-gray-500 font-medium uppercase">Elasticsearch</div>
          <div class="flex items-center gap-2 mt-1">
            <span
              :class="['w-2 h-2 rounded-full', status.elasticsearch.status === 'up' ? 'bg-emerald-500' : 'bg-red-500']"
            ></span>
            <span class="text-sm font-bold text-gray-900">
              {{ status.elasticsearch.status.toUpperCase() }}
            </span>
            <span v-if="status.elasticsearch.latency_ms !== null" class="text-sm text-slate-400">
              {{ status.elasticsearch.latency_ms }}ms
            </span>
          </div>
        </div>
      </div>

      <!-- 총 사용자 -->
      <div class="bg-gray-50 rounded-xl p-4 flex items-center gap-3">
        <div class="p-2 bg-indigo-100 rounded-lg">
           <span class="material-symbols-outlined text-xl text-indigo-600">group</span>
        </div>
        <div>
          <div class="text-xs text-gray-500 font-medium uppercase">Total Users</div>
          <div class="text-lg font-bold text-gray-900 mt-1">
            {{ formatNumber(status.counts.total_users) }}
          </div>
        </div>
      </div>

      <!-- 총 기사 -->
      <div class="bg-gray-50 rounded-xl p-4 flex items-center gap-3">
        <div class="p-2 bg-teal-100 rounded-lg">
           <span class="material-symbols-outlined text-xl text-teal-600">article</span>
        </div>
        <div>
          <div class="text-xs text-gray-500 font-medium uppercase">Total Articles</div>
          <div class="text-lg font-bold text-gray-900 mt-1">
            {{ formatNumber(status.counts.total_articles) }}
          </div>
        </div>
      </div>
    </div>
  </div>
</template>
