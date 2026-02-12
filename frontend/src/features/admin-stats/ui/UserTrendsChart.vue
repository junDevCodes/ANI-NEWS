<script setup lang="ts">
import { computed } from "vue";
import type { DailyUserStatsItem } from "@/entities/admin-stats/model/types";
import VChart from "vue-echarts";
import { use } from "echarts/core";
import { CanvasRenderer } from "echarts/renderers";
import { LineChart } from "echarts/charts";
import {
  TitleComponent,
  TooltipComponent,
  LegendComponent,
  GridComponent,
} from "echarts/components";

use([
  CanvasRenderer,
  LineChart,
  TitleComponent,
  TooltipComponent,
  LegendComponent,
  GridComponent,
]);

const props = defineProps<{
  data: DailyUserStatsItem[];
  summary: {
    avg_dau: number;
    total_new_users: number;
  };
}>();

const option = computed(() => {
  if (!props.data || props.data.length === 0) return {};
  const data = props.data;

  return {
    tooltip: {
      trigger: "axis",
    },
    xAxis: {
      type: "category",
      data: data.map((d) => d.label ?? d.date.slice(5)),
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
        name: "DAU",
        type: "line",
        smooth: true,
        data: data.map((d) => d.dau),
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
      {
        name: "New Users",
        type: "line",
        smooth: true,
        data: data.map((d) => d.new_users),
        lineStyle: {
          width: 2,
          color: "#10b981",
          type: "dashed",
        },
        itemStyle: {
          color: "#10b981",
        },
      },
    ],
  };
});
</script>

<template>
  <div class="bg-white rounded-2xl p-6 shadow-sm border border-gray-100 mb-8 min-h-[400px]">
    <div class="flex items-center justify-between mb-6">
      <h2 class="text-lg font-bold text-gray-800 flex items-center gap-2">
        <span class="w-1 h-5 bg-blue-500 rounded-full"></span>
        User Trends
      </h2>
      <!-- 요약 -->
      <div class="flex gap-4 text-sm text-gray-500">
        <div class="flex items-center gap-1">
          <div class="w-2 h-2 rounded-full bg-blue-500"></div>
          <span>Avg DAU: <strong class="text-gray-900">{{ summary.avg_dau }}</strong></span>
        </div>
        <div class="flex items-center gap-1">
          <div class="w-2 h-2 rounded-full bg-emerald-500"></div>
          <span>New: <strong class="text-gray-900">{{ summary.total_new_users }}</strong></span>
        </div>
      </div>
    </div>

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
