<script setup lang="ts">
import { computed } from "vue";
import type { TopKeyword } from "@/entities/admin-stats/model/types";
import VChart from "vue-echarts";
import { use } from "echarts/core";
import { CanvasRenderer } from "echarts/renderers";
import { TooltipComponent } from "echarts/components";
import "echarts-wordcloud";

use([CanvasRenderer, TooltipComponent]);

const props = defineProps<{
  keywords: TopKeyword[];
  title: string;
  colorClass: string; // 예: "bg-indigo-500"
}>();

const hasData = computed(() => props.keywords.length > 0);

const option = computed(() => {
  return {
    tooltip: { show: true },
    series: [
      {
        type: "wordCloud",
        shape: "circle",
        left: "center",
        top: "center",
        width: "90%",
        height: "90%",
        right: null,
        bottom: null,
        sizeRange: [12, 60],
        rotationRange: [-45, 90],
        rotationStep: 45,
        gridSize: 8,
        drawOutOfBound: false,
        textStyle: {
          fontFamily: "Inter, sans-serif",
          fontWeight: "bold",
          color: function () {
            return (
              "rgb(" +
              [
                Math.round(Math.random() * 160),
                Math.round(Math.random() * 160),
                Math.round(Math.random() * 160),
              ].join(",") +
              ")"
            );
          },
        },
        data: props.keywords.map((item) => ({
          name: item.keyword,
          value: item.count,
        })),
      },
    ],
  };
});
</script>

<template>
  <div class="bg-white rounded-2xl p-6 shadow-sm border border-gray-100 min-h-[400px]">
    <h2 class="text-lg font-bold text-gray-800 mb-4 flex items-center gap-2">
      <span :class="['w-1 h-5 rounded-full', colorClass]"></span>
      {{ title }}
    </h2>
    <div class="w-full h-[320px]">
      <v-chart v-if="hasData" class="chart" :option="option" autoresize />
      <div
        v-else
        class="h-full flex items-center justify-center text-sm text-gray-400"
      >
        키워드 데이터가 아직 없습니다.
      </div>
    </div>
  </div>
</template>

<style scoped>
.chart {
  height: 100%;
  width: 100%;
}
</style>
