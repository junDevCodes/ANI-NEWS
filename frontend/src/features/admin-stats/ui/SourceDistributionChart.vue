<script setup lang="ts">
import { computed } from "vue";
import VChart from "vue-echarts";
import { use } from "echarts/core";
import { CanvasRenderer } from "echarts/renderers";
import { BarChart } from "echarts/charts";
import {
  TooltipComponent,
  GridComponent,
} from "echarts/components";

use([CanvasRenderer, BarChart, TooltipComponent, GridComponent]);

const props = defineProps<{
  data: Record<string, number>;
}>();

const option = computed(() => {
  const sortedData = Object.entries(props.data)
    .sort((a, b) => b[1] - a[1]) // simple sort desc
    .slice(0, 10); // top 10

  return {
    tooltip: {
      trigger: "axis",
      axisPointer: { type: "shadow" },
    },
    grid: {
      top: "5%",
      left: "3%",
      right: "4%",
      bottom: "3%",
      containLabel: true,
    },
    xAxis: {
      type: "value",
    },
    yAxis: {
      type: "category",
      data: sortedData.map((d) => d[0]),
    },
    series: [
      {
        name: "Articles",
        type: "bar",
        data: sortedData.map((d) => d[1]),
        itemStyle: {
          borderRadius: [0, 4, 4, 0],
          color: "#6366f1",
        },
        barWidth: "60%",
      },
    ],
  };
});
</script>

<template>
  <div class="bg-white rounded-2xl p-6 shadow-sm border border-gray-100 min-h-[400px]">
    <h2 class="text-lg font-bold text-gray-800 mb-4 flex items-center gap-2">
      <span class="w-1 h-5 bg-teal-500 rounded-full"></span>
      Top Sources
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
