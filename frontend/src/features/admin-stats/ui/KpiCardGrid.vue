<script setup lang="ts">


interface KpiCard {
  label: string;
  value: number;
  change: number;
  icon: string;
}

defineProps<{
  cards: KpiCard[];
}>();

function formatNumber(value: number): string {
  if (value >= 10000) return `${(value / 10000).toFixed(1)}만`;
  if (value >= 1000) return `${(value / 1000).toFixed(1)}K`;
  return value.toLocaleString();
}

function formatChange(value: number): string {
  if (value > 0) return `+${value.toFixed(1)}%`;
  if (value < 0) return `${value.toFixed(1)}%`;
  return "0%";
}

function changeColor(value: number): string {
  if (value > 0) return "text-emerald-500";
  if (value < 0) return "text-red-500";
  return "text-gray-400";
}
</script>

<template>
  <section class="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-4 mb-6">
    <div
      v-for="kpi in cards"
      :key="kpi.label"
      class="bg-white rounded-2xl p-4 shadow-sm border border-gray-100 flex flex-col hover:shadow-md transition-shadow"
    >
      <div class="flex items-center justify-between mb-2">
        <span class="text-xs font-semibold text-gray-400 uppercase tracking-wider">
          {{ kpi.label }}
        </span>
        <div class="p-1.5 bg-blue-50 rounded-md">
           <span class="material-symbols-outlined text-sm text-blue-600">
            {{ kpi.icon }}
          </span>
        </div>
      </div>
      <div class="text-xl font-bold text-gray-900 mt-1">
        {{ formatNumber(kpi.value) }}
      </div>
      <div class="flex items-center gap-1 mt-2">
        <span :class="['text-xs font-medium', changeColor(kpi.change)]">
          {{ formatChange(kpi.change) }}
        </span>
        <span class="text-xs text-gray-400">vs 어제</span>
      </div>
    </div>
  </section>
</template>
