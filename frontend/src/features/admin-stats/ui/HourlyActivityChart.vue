<script setup lang="ts">
import { computed } from "vue";
import VChart from "vue-echarts";
import { use } from "echarts/core";
import { CanvasRenderer } from "echarts/renderers";
import { LineChart } from "echarts/charts";
import {
  TooltipComponent,
  GridComponent,
} from "echarts/components";

use([CanvasRenderer, LineChart, TooltipComponent, GridComponent]);

const props = defineProps<{
  data: Record<string, number>;
}>();

const option = computed(() => {
  const rawData = props.data;
  // Sort keys to ensure time order (0~23)
  const hours = Object.keys(rawData).sort((a, b) => Number(a) - Number(b));
  const values = hours.map((h) => rawData[h]);

  return {
    tooltip: {
      trigger: "axis",
    },
    xAxis: {
      type: "category",
      data: hours.map((h) => `${h}시`),
      boundaryGap: false,
    },
    yAxis: {
      type: "value",
    },
    grid: {
      top: "10%",
      left: "3%",
      right: "4%",
      bottom: "3%",
      containLabel: true,
    },
    series: [
      {
        name: "Articles",
        type: "line",
        smooth: true,
        data: values,
        areaStyle: {
          opacity: 0.3,
          color: {
            type: "linear",
            x: 0,
            y: 0,
            x2: 0,
            y2: 1,
            colorStops: [
              { offset: 0, color: "#3b82f6" },
              { offset: 1, color: "rgba(59,130,246,0.05)" },
            ],
          },
        },
        lineStyle: {
          width: 3,
          color: "#3b82f6",
        },
        itemStyle: {
          color: "#3b82f6",
        },
      },
    ],
  };
});
</script>

<template>
  <div class="bg-white rounded-2xl p-6 shadow-sm border border-gray-100 min-h-[400px]">
    <h2 class="text-lg font-bold text-gray-800 mb-4 flex items-center gap-2">
      <span class="w-1 h-5 bg-blue-500 rounded-full"></span>
      Hourly Article Distribution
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
