<script setup lang="ts">
import { computed } from "vue";
import type { CategoryDistribution } from "@/entities/admin-stats/model/types";
import VChart from 'vue-echarts'
import { use } from "echarts/core";
import { CanvasRenderer } from "echarts/renderers";
import { PieChart } from "echarts/charts";
import {
  TooltipComponent,
  LegendComponent,
} from "echarts/components";

use([
  CanvasRenderer,
  PieChart,
  TooltipComponent,
  LegendComponent,
]);

const props = defineProps<{
  data: CategoryDistribution[];
}>();

const option = computed(() => {
  if (!props.data) return {};
  const data = props.data.map((item) => ({
    name: item.category,
    value: item.count,
  }));

  // Sort data by count descending to identify top categories
  const sortedData = [...data].sort((a, b) => b.value - a.value);

  return {
    tooltip: {
      trigger: "item",
      formatter: "{b}: {c} ({d}%)",
    },
    legend: {
      type: "scroll",
      orient: "vertical",
      left: "left",
      itemWidth: 10,
      itemHeight: 10,
      // Limit legend to exclude less significant categories
      data: sortedData.slice(0, 10).map((item) => item.name),
    },
    series: [
      {
        name: "Categories",
        type: "pie",
        radius: ["40%", "70%"],
        avoidLabelOverlap: false,
        itemStyle: {
          borderRadius: 8,
          borderColor: "#fff",
          borderWidth: 2,
        },
        label: {
          show: false,
          position: "center",
        },
        emphasis: {
          label: {
            show: true,
            fontSize: 16,
            fontWeight: "bold",
            padding: [20, 0, 0, 0], // add some padding to prevent overlap
          },
        },
        labelLine: {
          show: false,
        },
        data: sortedData, // Use sorted data for better visual organization
      },
    ],
  };
});
</script>

<template>
  <div class="bg-white rounded-2xl p-6 shadow-sm border border-gray-100 min-h-[400px]">
    <h2 class="text-lg font-bold text-gray-800 mb-4 flex items-center gap-2">
      <span class="w-1 h-5 bg-orange-500 rounded-full"></span>
      Category Distribution
    </h2>
    <div class="w-full h-[320px]">
      <v-chart class="chart" :option="option" autoresize />
    </div>
  </div>
</template>

<style scoped>
.chart {
  height: 100%;
  width: 100%;
}
</style>
